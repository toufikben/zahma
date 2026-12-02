"""مصادر القياس — كل مصدر يرث `TrafficSource`.

`licensed.LicensedSource` هو الباب الذي لا يُفتح بلا ترخيص موثّق.
"""

from zahma.sources.base import (
    Incident,
    RouteSample,
    SegmentSample,
    SourceError,
    SourceResult,
    TrafficSource,
)
from zahma.sources.licensed import (
    LicenseTerms,
    LicensedSource,
    SourceNotLicensed,
    assert_no_unlicensed_source,
)

__all__ = [
    "Incident",
    "LicenseTerms",
    "LicensedSource",
    "RouteSample",
    "SegmentSample",
    "SourceError",
    "SourceNotLicensed",
    "SourceResult",
    "TrafficSource",
    "assert_no_unlicensed_source",
]
