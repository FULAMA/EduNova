from src.tenancy.domain.services.tenant_slug_service import (
    MAX_TENANT_SLUG_LENGTH,
    TenantSlugService,
)


def test_long_establishment_identifier_fits_the_login_field():
    slug = TenantSlugService.generate_unique_slug("École " + "a" * 195, lambda _: False)
    assert len(slug) <= MAX_TENANT_SLUG_LENGTH
    assert slug.startswith("ecole-")
    assert not slug.endswith("-")


def test_single_character_normalized_identifier_can_be_used_for_login():
    slug = TenantSlugService.generate_unique_slug("A!", lambda _: False)
    assert slug == "a-etablissement"
    assert len(slug) >= 2


def test_numbered_identifiers_keep_the_suffix_within_the_limit():
    name = "A" * 79 + " B" * 30
    taken = {"a" * 79, "a" * 78 + "-2"}
    slug = TenantSlugService.generate_unique_slug(name, taken.__contains__)
    assert slug == "a" * 78 + "-3"
    assert len(slug) == MAX_TENANT_SLUG_LENGTH


def test_identifier_has_no_double_hyphen_when_truncated_at_a_separator():
    name = "a" * 77 + " " + "b" * 50
    slug = TenantSlugService.generate_unique_slug(name, lambda _: True, max_attempts=2)
    assert len(slug) <= MAX_TENANT_SLUG_LENGTH
    assert "--" not in slug
