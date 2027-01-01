"""Module for registering and managing check suites."""

from rasqc.checksuite import CheckSuite, StacCheckSuite

from typing import Dict, List

# Dictionary of available check suites
CHECKSUITES: Dict[str, "CheckSuite"] = {
    "ffrd": CheckSuite(),
    "ras_stac_ffrd": StacCheckSuite(),
    "hms_stac_ffrd": StacCheckSuite(),
    "ble": CheckSuite(),
    "stability": CheckSuite(),
    "mesh": CheckSuite(),
    "oned": CheckSuite(),
    "scdot": CheckSuite(),
}


def register_check(suite_names: List[str], dependencies: List[str] = []):
    """Register a checker with one or more check suites.

    Parameters
    ----------
        suite_names: List of suite names to register the checker with.

    Returns
    -------
        callable: Decorator function that registers the checker.

    Raises
    ------
        ValueError: If a suite name is not found in CHECKSUITES.
    """

    def decorator(check_class):
        """Register the decorated checker class with the specified suites.

        Parameters
        ----------
            check_class: The checker class to register.

        Returns
        -------
            The original checker class.

        Raises
        ------
            ValueError: If a suite name is not found in CHECKSUITES.
        """
        for suite_name in suite_names:
            if suite_name in CHECKSUITES:
                CHECKSUITES[suite_name].add_check(check_class(), dependencies)
            else:
                raise ValueError(f"Suite '{suite_name}' not found.")
        return check_class

    return decorator


def compose_suite(suite_name: str, source_suites: List[str]) -> CheckSuite:
    """Build a check suite as the union of other registered suites.

    Call this after the checker modules have been imported, so the source
    suites are already populated. Checks are keyed by class name, so a check
    registered in more than one source suite is only run once.

    Parameters
    ----------
        suite_name: Name of the new suite to add to CHECKSUITES.
        source_suites: Names of the registered suites to combine.

    Returns
    -------
        CheckSuite: The composed suite.

    Raises
    ------
        ValueError: If a source suite name is not found in CHECKSUITES.
    """
    suite = CheckSuite()
    for source_name in source_suites:
        if source_name not in CHECKSUITES:
            raise ValueError(f"Suite '{source_name}' not found.")
        source = CHECKSUITES[source_name]
        for check_name, check in source.checks.items():
            suite.add_check(check, list(source.dependencies.get(check_name, [])))
    CHECKSUITES[suite_name] = suite
    return suite
