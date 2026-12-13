from hypatia.sources.nea.db import ExoPlanetStarCollection
from hypatia.sources.simbad.batch import get_star_data_batch
from hypatia.sources.simbad.ops import get_main_id, get_match_name
from hypatia.object_params import SingleParam, expected_params_dict, ObjectParams
from hypatia.sources.nea.query import query_nea, set_data_by_host, hypatia_host_name_rank_order, non_parameter_fields
from hypatia.configs.source_settings import (nea_names_that_cause_wrong_simbad_references, nea_ref, known_micro_names,
                                             system_designations)
from hypatia.configs.env_load import MONGO_DATABASE


nea_collection = ExoPlanetStarCollection(collection_name='nea')
nea_names_match_names_to_ignore = {get_match_name(nea_name)
                                   for nea_name in nea_names_that_cause_wrong_simbad_references}


def get_nea_ids(nea_ids: set[str]) -> set[str]:
    return  {nea_id for nea_id in nea_ids if get_match_name(nea_id) not in nea_names_match_names_to_ignore}


def get_nea_data(test_name: str) -> dict or None:
    star_name = get_main_id(test_name, test_origin='nea')
    nea_doc = nea_collection.find_by_id(star_name)
    if nea_doc:
        return nea_doc
    return None


def needs_micro_lense_name_change(nea_name: str) -> None or str:
    nea_name_lower = nea_name.lower()
    if '-' not in nea_name:
        return None
    name_prefix = nea_name_lower.split('-', 1)[0]
    if name_prefix not in known_micro_names:
        return None
    system_designation = ''
    if ' ' in nea_name and nea_name_lower.rsplit(' ', 1)[-1] in system_designations:
        nea_name, system_designation = nea_name.rsplit(' ', 1)
        system_designation = ' ' + system_designation
    if nea_name.lower().endswith('l'):
        return nea_name[:-1] + system_designation
    else:
        return None


def upload_to_database(planets_by_host_name: dict[str, dict[str, any]], test_origin: str = 'nea'):
    # make a list of star-names tuples to be used in the main_id search
    search_ids = []
    has_micro_lens_names = []
    for host_name, host_data in planets_by_host_name.items():
        # every star must have a nea_name that is not empty
        nea_name = host_data['nea_name']
        if not nea_name:
            raise ValueError(
                f'No valid name found for host, this is not supposed to happen, see host_data: {host_data}')
        nea_ids = {host_data[param] for param in hypatia_host_name_rank_order if param in host_data.keys()}
        names_to_try = get_nea_ids(nea_ids)
        mirco_name_for_simbad = needs_micro_lense_name_change(nea_name)
        has_micro_lens_name = mirco_name_for_simbad is not None
        if has_micro_lens_name:
            names_to_try = set([mirco_name_for_simbad] + list(names_to_try))
        search_ids.append(tuple(names_to_try))
        has_micro_lens_names.append(has_micro_lens_name)
    # update or get all the name data for these stars from SIMBAD
    star_docs = get_star_data_batch(search_ids=search_ids, test_origin=test_origin,
                                    has_micro_lens_names=has_micro_lens_names)
    nea_docs = []
    unique_names = {}
    for (host_name, host_data), star_doc in zip(planets_by_host_name.items(), star_docs):
        simbad_id = star_doc['_id']
        if simbad_id in unique_names:
            raise ValueError(f'NEA names are not unique: {simbad_id} links to both {host_name} and {unique_names[simbad_id]}.')
        else:
            unique_names[simbad_id] = host_name
        mongo_format = {'_id': star_doc['_id'], 'attr_name': star_doc['attr_name'],
                        'planet_letters': list(host_data['planets'].keys()), **host_data}
        # test that the formating will work when this data is returned from the database, but do not use the returned data
        format_to_hypatia(mongo_format)
        nea_docs.append(mongo_format)
    nea_collection.add_many(nea_docs)


def format_to_hypatia(mongo_format: dict, is_planetary: bool = False) -> dict:
    # do parameter and unit assignment
    hypatia_format = {}
    for param, nea_values in mongo_format.items():
        if param == 'planets':
            planet_data = {planet_letter: format_to_hypatia(planet_values, is_planetary=True)
                           for planet_letter, planet_values in nea_values.items()}
            hypatia_format['planets'] = planet_data
        elif param in non_parameter_fields:
            hypatia_format[param] = nea_values
        elif param in expected_params_dict.keys():
            if is_planetary:
                object_params = hypatia_format.setdefault('planetary', ObjectParams())
            else:
                object_params = hypatia_format.setdefault('stellar', ObjectParams())
            units = expected_params_dict[param]['units']
            if units == 'string':
                object_params[param] = SingleParam.strict_format(param_name=param, value=nea_values,
                                                                 ref=nea_ref, units=units)
            else:
                object_params[param] = SingleParam.strict_format(param_name=param, **nea_values,
                                                                 ref=nea_ref, units=units)
        else:
            raise KeyError(f'Unexpected parameter: {param} in host data: {mongo_format} from NEA. Does this parameter need to be added to the allowed parameters file?')
    return hypatia_format


def refresh_nea_data(verbose: bool = False):
    nea_collection.reset()
    if verbose:
        print('Refreshing NEA data')
    upload_to_database(set_data_by_host(query_nea()))
    if verbose:
        print('NEA data refreshed')


def export_nea(db_name: str = MONGO_DATABASE, verbose: bool = True) -> int:
    """Copy the planet table from the pipeline's working collection (metadata.nea, which a run refreshes
    from the NASA Exoplanet Archive and reads) into the database a run uploads its results to, as
    <db_name>.nea; returns how many hosts were copied. The website reads the planets from there, beside the
    catalog and the summary, so it needs one database and shows the planets the catalog was built with
    (the owner's decision, 2026-12-13)."""
    if db_name == nea_collection.db_name:
        raise ValueError(f"'{db_name}' holds the pipeline's own planet table; export it to another database")
    target = ExoPlanetStarCollection(db_name=db_name, collection_name='nea', verbose=verbose)
    target.reset()
    nea_docs = list(nea_collection.find_all())
    if nea_docs:
        target.add_many(nea_docs)
    if verbose:
        print(f'Exported {len(nea_docs)} planet hosts from {nea_collection.db_name}.nea to {db_name}.nea')
    return len(nea_docs)


def get_all_nea() -> list[dict[str, any]]:
    """Get all the data from the Hypatia NEA sources in MongoDB"""
    return [format_to_hypatia(mongo_format) for mongo_format in nea_collection.find_all()]


if __name__ == '__main__':
    refresh_nea_data()
    nea_docs_test = get_all_nea()
