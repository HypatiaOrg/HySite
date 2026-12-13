import astroquery.mast


class TICNameNotResolved(Exception):
    """MAST could not turn the star's name into a position, so the TIC was never searched."""


def query_tic_data(allowed_star_name: str):
    """One star's row of the TESS Input Catalog, or None when the TIC has no star at that position.

    MAST first turns the name into a sky position with a name resolver that leans on SIMBAD. When the
    resolver fails, the TIC has not been searched at all, which is a different answer from 'not in the
    TIC': on 2026-12-13, with SIMBAD's main server down, no Gaia DR2 name could be resolved while the
    same stars were found under their 2MASS names. That case raises TICNameNotResolved."""
    # preform the TIC sources Query
    try:
        print(f'  Querying TIC for {allowed_star_name}')
        raw_tic_data = astroquery.mast.Catalogs.query_object(allowed_star_name, catalog="TIC", radius=0.0001)
    except astroquery.exceptions.ResolverError as resolver_error:
        raise TICNameNotResolved(allowed_star_name) from resolver_error
    else:
        # broadcast the table data into a dictionary
        raw_tic_dict = dict(raw_tic_data)
        # clean the dictionary to reveal only the data
        tic_dict = {key: str(raw_tic_dict[key]).split("\n")[2:] for key in raw_tic_dict.keys()}
        if tic_dict["ID"]:
            return tic_dict
        return None
