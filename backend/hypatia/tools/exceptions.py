class StarNameNotFound(Exception):
    """ An exception for when a star name is not found in the database and other options are not available."""


class ElementNameErrorInCatalog(Exception):
    """ An exception for when an element name is not found in the catalog."""


class UnknownParameter(ValueError):
    """A parameter or column name in a request that the catalog does not know: the API views answer it with a
    400 and this message, where a parser's KeyError made a 500 (2026-12-07). Raised by the API's parsers and by
    the table pipeline for a sort field that is not a column of the table (2026-12-07)."""
