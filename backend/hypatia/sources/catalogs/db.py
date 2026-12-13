"""
The catalog file (catalog_file.csv) kept in the database: one document per row of the file, as the file
had it when a pipeline run uploaded its results.

The website does not read this collection; the summary document carries the catalogs the site shows. This
is the record of the whole file a run was made from, in the metadata database beside the pipeline's other
tables (the owner's decision, 2026-12-13).
"""
from hypatia.collect import BaseCollection
from hypatia.tools.table_read import row_dict
from hypatia.configs.file_paths import default_catalog_file

# the file's column that names a catalog; it is the document's _id
key_column = 'short'


class CatalogFileCollection(BaseCollection):
    validator = {
        '$jsonSchema': {
            'bsonType': 'object',
            'title': 'The validator schema for a row of the catalog file',
            'required': ['_id', 'row'],
            'properties': {
                '_id': {
                    'bsonType': 'string',
                    'description': "the catalog's short name, the file's column 'short'; unique"
                },
                'row': {
                    'bsonType': 'int',
                    'description': 'the position of the row in the file, counted from 0, so the file can be '
                                   'written out again in its own order'
                },
            }
        }
    }

    def create_indexes(self):
        self.collection_add_index(index_name='row', unique=True)


def catalog_file_records(catalog_input_file: str = default_catalog_file) -> list[dict]:
    """Read the catalog file into one record per row: every column as the file has it, the short name as
    _id and the row's position as 'row'. A short name used twice is an error in the file and is refused
    here, before anything is uploaded."""
    rows = row_dict(catalog_input_file, delimiter=',', key=None)
    records = []
    seen = {}
    for row_index, row in enumerate(rows):
        short_name = str(row[key_column])
        if short_name in seen:
            raise ValueError(f"The catalog '{short_name}' is in {catalog_input_file} twice, "
                             f'in rows {seen[short_name]} and {row_index} (counted from 0 after the header)')
        seen[short_name] = row_index
        records.append({'_id': short_name, 'row': row_index, **row})
    return records


def upload_catalog_file(catalog_input_file: str = default_catalog_file,
                        db_name: str = 'metadata', collection_name: str = 'catalogs', verbose: bool = True) -> int:
    """Replace the collection with the catalog file's rows; returns how many were uploaded. The file is read
    and checked first, so a bad file leaves the collection as it was."""
    records = catalog_file_records(catalog_input_file=catalog_input_file)
    catalog_file_db = CatalogFileCollection(db_name=db_name, collection_name=collection_name, verbose=verbose)
    catalog_file_db.reset()
    if records:
        catalog_file_db.add_many(records)
    if verbose:
        print(f'Uploaded {len(records)} rows of {catalog_input_file} to {db_name}.{collection_name}')
    return len(records)
