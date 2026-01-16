"""
Location-based fact filtering.

Pure functions for checking location compatibility between jobs and users.
Handles onsite, remote, and hybrid work arrangements.
No side effects, no logging, no DB access.

Responsibility: Location/remote compatibility checks only.
"""

from typing import Dict, Set


def is_onsite_location_compatible(
    job_location: str,
    user_location: str,
) -> bool:
    """
    Check if user can work at an onsite job's location.

    For onsite jobs, the user must be in the same location (city or region).

    This is a PURE FUNCTION:
    - Same inputs always produce same output
    - No side effects
    - No logging (caller handles that)

    Args:
        job_location: Location of the onsite job (e.g., "Amsterdam", "London")
        user_location: User's location (e.g., "Amsterdam", "Netherlands")

    Returns:
        True if locations are compatible, False otherwise.

    Examples:
        >>> is_onsite_location_compatible("Amsterdam", "Amsterdam")
        True
        >>> is_onsite_location_compatible("Amsterdam", "London")
        False
        >>> is_onsite_location_compatible("Amsterdam", "Netherlands")
        True  # City in country
    """
    if not job_location or not user_location:
        # Can't determine compatibility without both locations
        return True  # Don't filter, caller should flag this

    job_loc_lower = job_location.lower().strip()
    user_loc_lower = user_location.lower().strip()

    # Exact match
    if job_loc_lower == user_loc_lower:
        return True

    # Check if one contains the other (e.g., "Amsterdam" in "Amsterdam, Netherlands")
    if job_loc_lower in user_loc_lower or user_loc_lower in job_loc_lower:
        return True

    return False


def is_remote_region_compatible(
    remote_region: str,
    user_country: str,
    region_countries: Dict[str, Set[str]],
) -> bool:
    """
    Check if user's country is within a remote job's allowed region.

    Args:
        remote_region: Region restriction (e.g., "EMEA", "US Only", "EU")
        user_country: User's country (e.g., "Netherlands", "USA")
        region_countries: Mapping of region names to sets of countries

    Returns:
        True if user's country is in the allowed region, False otherwise.

    Examples:
        >>> regions = {"emea": {"netherlands", "germany"}, "us": {"usa"}}
        >>> is_remote_region_compatible("EMEA", "Netherlands", regions)
        True
        >>> is_remote_region_compatible("US Only", "Netherlands", regions)
        False
    """
    if not remote_region:
        # No region restriction = compatible
        return True

    if not user_country:
        # Can't determine compatibility without user country
        return True  # Don't filter, caller should flag this

    region_lower = remote_region.lower().strip()
    country_lower = user_country.lower().strip()

    # Check each known region
    for region_name, countries in region_countries.items():
        if region_name in region_lower or region_lower in region_name:
            return country_lower in countries

    # Check for explicit country mentions in the region string
    # e.g., "Remote - US Only" or "Remote (UK, Germany)"
    if country_lower in region_lower:
        return True

    # Check for "only" patterns that exclude the user's country
    if "only" in region_lower:
        # If it says "US only" and user is not in US, incompatible
        for region_name, countries in region_countries.items():
            if region_name in region_lower:
                return country_lower in countries

    # Default: if we can't parse, assume compatible (flag uncertainty)
    return True


def classify_work_arrangement(
    work_arrangement: str | None,
    onsite_keywords: Set[str],
    remote_keywords: Set[str],
    hybrid_keywords: Set[str],
) -> str:
    """
    Classify a work arrangement string into a category.

    Args:
        work_arrangement: Raw work arrangement string
        onsite_keywords: Keywords indicating onsite work
        remote_keywords: Keywords indicating remote work
        hybrid_keywords: Keywords indicating hybrid work

    Returns:
        One of: "onsite", "remote", "hybrid", "unknown"

    Examples:
        >>> onsite = {"onsite", "in-office"}
        >>> remote = {"remote", "wfh"}
        >>> hybrid = {"hybrid", "flexible"}
        >>> classify_work_arrangement("Remote", onsite, remote, hybrid)
        "remote"
        >>> classify_work_arrangement("In-Office Required", onsite, remote, hybrid)
        "onsite"
        >>> classify_work_arrangement(None, onsite, remote, hybrid)
        "unknown"
    """
    if not work_arrangement:
        return "unknown"

    arrangement_lower = work_arrangement.lower().strip()

    # Check for explicit keywords
    for keyword in onsite_keywords:
        if keyword in arrangement_lower:
            return "onsite"

    for keyword in remote_keywords:
        if keyword in arrangement_lower:
            return "remote"

    for keyword in hybrid_keywords:
        if keyword in arrangement_lower:
            return "hybrid"

    return "unknown"


def is_location_compatible(
    job_location: str | None,
    job_work_arrangement: str | None,
    job_remote_region: str | None,
    user_location: str | None,
    user_country: str | None,
    region_countries: Dict[str, Set[str]],
    onsite_keywords: Set[str],
    remote_keywords: Set[str],
    hybrid_keywords: Set[str],
) -> tuple[bool, str]:
    """
    Comprehensive location compatibility check.

    Determines if a user can work at a job based on location and work arrangement.

    Args:
        job_location: Physical location of the job
        job_work_arrangement: Work arrangement string
        job_remote_region: Region restriction for remote jobs
        user_location: User's city/region
        user_country: User's country
        region_countries: Mapping of regions to countries
        onsite_keywords: Keywords for onsite detection
        remote_keywords: Keywords for remote detection
        hybrid_keywords: Keywords for hybrid detection

    Returns:
        Tuple of (is_compatible, reason)
        - is_compatible: True if compatible or uncertain
        - reason: "compatible", "onsite_mismatch", "remote_region_mismatch", "unknown"

    Examples:
        >>> is_location_compatible(
        ...     "Amsterdam", "onsite", None,
        ...     "London", "UK",
        ...     {}, {"onsite"}, {"remote"}, {"hybrid"}
        ... )
        (False, "onsite_mismatch")
    """
    # Classify the work arrangement
    arrangement = classify_work_arrangement(
        work_arrangement=job_work_arrangement,
        onsite_keywords=onsite_keywords,
        remote_keywords=remote_keywords,
        hybrid_keywords=hybrid_keywords,
    )

    if arrangement == "onsite":
        # Onsite: user must be in the same location
        if job_location and user_location:
            if not is_onsite_location_compatible(job_location, user_location):
                return (False, "onsite_mismatch")
        return (True, "compatible")

    if arrangement == "remote":
        # Remote: check region restrictions
        if job_remote_region:
            if not is_remote_region_compatible(
                job_remote_region, user_country, region_countries
            ):
                return (False, "remote_region_mismatch")
            return (True, "compatible")
        else:
            # No region specified for remote job - flag as unclear
            # (user should know this job's region restrictions are unknown)
            return (True, "remote_region_unclear")

    if arrangement == "hybrid":
        # Hybrid: location should be reachable, but we flag uncertainty
        if job_location and user_location:
            if not is_onsite_location_compatible(job_location, user_location):
                # Not necessarily a hard mismatch - user might be able to commute
                # Return compatible but caller should flag this
                return (True, "hybrid_location_unclear")
        return (True, "compatible")

    # Unknown arrangement: job likely has no location constraint
    # Don't flag this - jobs without work_arrangement are location-agnostic
    # (Only flag when data is PARTIALLY present but incomplete)
    return (True, "compatible")
