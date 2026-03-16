"""Publication venue advisor with timeline calculations."""

from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional


@dataclass
class VenueTemplate:
    """Template for recurring publication targets."""

    name: str
    venue_type: str
    url: str
    month: Optional[int] = None
    day: Optional[int] = None
    rolling: bool = False
    notes: str = ""


class PublicationAdvisor:
    """Suggest publication venues and compute nearest target cycle."""

    def __init__(self) -> None:
        """Initialize with reusable venue templates."""
        self._common_conferences = [
            VenueTemplate(
                name="AAAI Conference on Artificial Intelligence",
                venue_type="conference",
                url="https://aaai.org/conference/",
                month=8,
                day=15,
                notes="Typical abstract/full submission window is in Aug-Sep.",
            ),
            VenueTemplate(
                name="IJCAI",
                venue_type="conference",
                url="https://ijcai.org/",
                month=1,
                day=20,
                notes="Typical paper deadline is around Jan.",
            ),
            VenueTemplate(
                name="NeurIPS Datasets and Benchmarks Track",
                venue_type="conference",
                url="https://neurips.cc/",
                month=5,
                day=20,
                notes="Typical deadline around May.",
            ),
        ]

        self._air_quality = [
            VenueTemplate(
                name="ACM SIGSPATIAL",
                venue_type="conference",
                url="https://sigspatial.org/",
                month=5,
                day=10,
                notes="Good for geospatial forecasting pipelines.",
            ),
            VenueTemplate(
                name="IEEE International Conference on Big Data",
                venue_type="conference",
                url="https://bigdataieee.org/",
                month=6,
                day=5,
                notes="Strong fit for urban data forecasting work.",
            ),
            VenueTemplate(
                name="Atmospheric Environment",
                venue_type="journal",
                url="https://www.sciencedirect.com/journal/atmospheric-environment",
                rolling=True,
                notes="Journal submissions are typically rolling.",
            ),
            VenueTemplate(
                name="Environmental Modelling and Software",
                venue_type="journal",
                url="https://www.sciencedirect.com/journal/environmental-modelling-and-software",
                rolling=True,
                notes="Journal submissions are typically rolling.",
            ),
            VenueTemplate(
                name="KDD Workshop on Urban Computing",
                venue_type="workshop",
                url="https://kdd.org/",
                month=4,
                day=25,
                notes="Workshop deadlines usually align with KDD cycle.",
            ),
        ]

        self._wireless_localization = [
            VenueTemplate(
                name="IEEE ICC",
                venue_type="conference",
                url="https://icc2026.ieee-icc.org/",
                month=10,
                day=10,
                notes="Communications and wireless systems focus.",
            ),
            VenueTemplate(
                name="IEEE GLOBECOM",
                venue_type="conference",
                url="https://globecom2026.ieee-globecom.org/",
                month=4,
                day=15,
                notes="Strong venue for wireless localization methods.",
            ),
            VenueTemplate(
                name="IEEE Transactions on Wireless Communications",
                venue_type="journal",
                url="https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=7693",
                rolling=True,
                notes="Journal submissions are typically rolling.",
            ),
            VenueTemplate(
                name="IEEE/ION Position, Location and Navigation Symposium (PLANS)",
                venue_type="workshop",
                url="https://www.ion.org/plans/",
                month=11,
                day=15,
                notes="Positioning/localization oriented community.",
            ),
        ]

    def recommend(self, thesis_text: str, today: Optional[date] = None) -> Dict[str, object]:
        """Return publication recommendations with timeline metrics."""
        current = today or date.today()
        topic = thesis_text.strip().lower()

        candidates: List[VenueTemplate] = []
        if any(token in topic for token in ["pm2.5", "air", "pollution", "environment"]):
            candidates.extend(self._air_quality)
        if any(token in topic for token in ["wifi", "wireless", "localisation", "localization"]):
            candidates.extend(self._wireless_localization)

        candidates.extend(self._common_conferences)
        # Preserve order while removing duplicates by name.
        seen = set()
        ordered = []
        for venue in candidates:
            if venue.name not in seen:
                seen.add(venue.name)
                ordered.append(venue)

        rows = [self._to_row(venue=venue, current=current) for venue in ordered[:10]]

        return {
            "reference_date": current.isoformat(),
            "targets": rows,
            "notes": "Dates are planning estimates based on typical annual cycles. Verify official CFP pages.",
        }

    def _to_row(self, venue: VenueTemplate, current: date) -> Dict[str, object]:
        """Convert template to timeline-aware row."""
        if venue.rolling:
            return {
                "name": venue.name,
                "type": venue.venue_type,
                "url": venue.url,
                "deadline": "Rolling",
                "days_remaining": None,
                "target_cycle": "Current",
                "status": "Open",
                "notes": venue.notes,
            }

        if venue.month is None or venue.day is None:
            return {
                "name": venue.name,
                "type": venue.venue_type,
                "url": venue.url,
                "deadline": "Unknown",
                "days_remaining": None,
                "target_cycle": "Unknown",
                "status": "Needs verification",
                "notes": venue.notes,
            }

        candidate = date(current.year, venue.month, venue.day)
        if candidate < current:
            candidate = date(current.year + 1, venue.month, venue.day)

        days_remaining = (candidate - current).days

        # If deadline is essentially immediate (today/tomorrow), plan for next cycle.
        if days_remaining <= 1:
            candidate = date(candidate.year + 1, venue.month, venue.day)
            days_remaining = (candidate - current).days
            status = "Too close: target next cycle"
        elif days_remaining <= 30:
            status = "Urgent prep window"
        elif days_remaining <= 120:
            status = "Active planning window"
        else:
            status = "Long-horizon planning"

        return {
            "name": venue.name,
            "type": venue.venue_type,
            "url": venue.url,
            "deadline": candidate.isoformat(),
            "days_remaining": days_remaining,
            "target_cycle": str(candidate.year),
            "status": status,
            "notes": venue.notes,
        }
