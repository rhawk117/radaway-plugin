"""The one base every radaway package's failures derive from, so a CLI can catch them all."""


class RadawayError(Exception):
    pass
