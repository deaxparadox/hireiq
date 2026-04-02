"""SC-4: Tests for multi-language user support in language filtering."""

from services.filtering.fact_filter import _check_language
from services.filtering.models import Job, UserProfile
from services.filtering.constants import LANGUAGE_ALIASES


def _job(lang=None):
    return Job(id="j1", title="Engineer", language=lang)


def _user(lang=None):
    return UserProfile(id="u1", language=lang)


class TestMultiLanguageFilter:
    """SC-4: user with comma-separated working_language_pref."""

    def test_single_user_lang_matches(self):
        r = _check_language(_job("English"), _user("English"), LANGUAGE_ALIASES)
        assert not r.should_remove

    def test_single_user_lang_no_match(self):
        r = _check_language(_job("nl"), _user("English"), LANGUAGE_ALIASES)
        assert r.should_remove

    def test_multi_user_lang_second_matches(self):
        """User speaks 'English, Dutch' and job requires 'nl' -> kept (Dutch matches nl)."""
        r = _check_language(_job("nl"), _user("English, Dutch"), LANGUAGE_ALIASES)
        assert not r.should_remove

    def test_multi_user_lang_first_matches(self):
        r = _check_language(_job("English"), _user("English, Dutch"), LANGUAGE_ALIASES)
        assert not r.should_remove

    def test_multi_user_lang_none_match(self):
        r = _check_language(_job("German"), _user("English, Dutch"), LANGUAGE_ALIASES)
        assert r.should_remove

    def test_multi_user_multi_job_cross_match(self):
        """Job accepts 'German, Dutch', user speaks 'English, Dutch' -> kept."""
        r = _check_language(_job("German, Dutch"), _user("English, Dutch"), LANGUAGE_ALIASES)
        assert not r.should_remove

    def test_user_null_lang_no_filter(self):
        r = _check_language(_job("English"), _user(None), LANGUAGE_ALIASES)
        assert not r.should_remove

    def test_job_null_lang_flagged(self):
        r = _check_language(_job(None), _user("English"), LANGUAGE_ALIASES)
        assert not r.should_remove
        assert r.flag is not None

    def test_alias_match_in_multi(self):
        """User speaks 'English, nl' and job requires 'Dutch' -> kept (nl alias)."""
        r = _check_language(_job("Dutch"), _user("English, nl"), LANGUAGE_ALIASES)
        assert not r.should_remove

    def test_empty_user_lang_string_no_filter(self):
        r = _check_language(_job("English"), _user(""), LANGUAGE_ALIASES)
        assert not r.should_remove
