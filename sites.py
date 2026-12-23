"""Per-site routing and file ownership for the single-space GitBook repositories."""

from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class Site:
    repository: str
    title: str
    source: str
    managed_roots: tuple[str, ...]
    home: str = "overview"
    summary_routes: bool = True
    copy_all_assets: bool = False
    strip_header_widths: bool = True
    use_card_labels: bool = True
    navbar_groups: tuple[str, ...] = ()
    spreadsheet_label: str = ""

    @property
    def association(self) -> bool:
        return self.repository == "web3association"


SITES = (
    # The Intelligence topics have the same display name and distinct GitBook directories.
    Site("economy2-intelligence", "Intelligence", "intelligence-economy2", ()),
    Site("politics2-intelligence", "Intelligence", "intelligence-politics2", ()),
    Site(
        "contributionism", "Contributionism", "gitbook",
        (
            "introduction",
            "introduction-and-scope",
            "reconsidering-perpetual-ownership",
            "considering-the-need-for-contribution-linked-rights",
            "the-contributionist-framework",
            "choosing-an-organisational-design",
            "valuing-and-rewarding-contributions",
            "governance-and-accountability",
            "implementation-and-organisational-lifecycle",
            "worked-examples-and-evaluation",
            "comparisons-limitations-and-open-questions",
            "future-implications-and-broader-interpretations",
            "background",
            "resources",
        ),
    ),
    Site(
        "web3treasuries-contributors", "Contributors", "contributors",
        (
            "argument",
            "looking-ahead",
            "related-topics",
        ),
        summary_routes=False,
        copy_all_assets=True,
        strip_header_widths=False,
        use_card_labels=False,
        navbar_groups=("🙋 Contributors", "Contributors"),
    ),
    Site(
        "web3treasuries-funding", "Funding", "funding",
        (
            "process",
            "approaches",
            "contributions",
            "incentives",
            "related-topics",
        ),
        use_card_labels=False,
    ),
    Site(
        "politics2-governance", "Governance", "gitbook",
        (
            "introduction",
            "understanding-public-decisions",
            "the-decision-catalogue",
            "local-regional-and-national-decisions",
            "international-governance",
            "governing-public-revenue-and-spending",
            "governance-systems",
            "voting-and-participation",
            "delivery-accountability-and-review",
            "superintelligence-and-public-decisions",
            "worked-examples",
            "governance-in-practice",
            "evidence-and-open-questions",
            "background",
            "resources",
        ),
    ),
    Site(
        "politics2-identity", "Identity", "gitbook",
        (
            "introduction",
            "understanding-identity",
            "identity-in-the-digital-era",
            "types-of-identity-system",
            "self-sovereign-identity",
            "identity-and-web3-networks",
            "identity-and-political-governance",
            "identity-reputation-and-collateral",
            "wider-uses-of-identity",
            "rights-risks-and-safeguards",
            "identity-systems-in-practice",
            "adoption-and-evaluation",
            "evidence-and-open-questions",
            "background",
            "resources",
        ),
    ),
    Site(
        "web3treasuries-income", "Income", "income",
        (
            "approaches",
            "related-topics",
        ),
        summary_routes=False,
        strip_header_widths=False,
        use_card_labels=False,
    ),
    Site(
        "economy2-land", "Land", "land",
        (
            "introduction",
            "introduction-and-scope",
            "land-and-ownership",
            "problems-with-current-land-arrangements",
            "the-land-value-tax-mechanism",
            "valuing-land",
            "real-world-land-tax-systems",
            "evidence-and-worked-examples",
            "policy-design-and-transition",
            "background",
            "resources",
        ),
    ),
    Site(
        "politics2-law", "Law", "gitbook",
        (
            "introduction",
            "understanding-law",
            "good-laws",
            "deciding-laws",
            "universal-national-regional-and-local-laws",
            "the-natural-law-institute",
            "punishment-remedies-and-justice",
            "lawfare-correction-and-accountability",
            "evidence-and-open-questions",
            "background",
            "resources",
        ),
    ),
    Site(
        "economy2-money", "Money", "gitbook",
        (
            "introduction",
            "money",
            "web3-networks",
            "web3-network-coins",
            "web3-tokens",
            "background",
            "resources",
        ),
        spreadsheet_label="Open the comparison spreadsheet",
    ),
    Site(
        "economy2-networks", "Networks", "gitbook",
        (
            "choosing-a-network",
            "evidence-and-adoption",
            "governance-and-exit",
            "how-transfers-work",
            "introduction",
            "resources",
            "web3-network-coins",
            "web3-networks",
        ),
        spreadsheet_label="Open the comparison spreadsheet",
    ),
    Site(
        "economy2-organisations", "Organisations", "gitbook",
        (
            "choosing-a-reform",
            "choosing-an-organisational-design",
            "evidence-from-organisations",
            "governance-and-accountability",
            "implementation-and-organisational-lifecycle",
            "introduction",
            "organisations-and-the-wider-economy",
            "ownership-and-control",
            "resources",
            "superintelligence-and-organisations",
            "temporary-financial-and-governance-rights",
            "valuing-and-rewarding-contributions",
            "which-contributions-justify-which-rights",
            "worked-examples-and-evaluation",
        ),
    ),
    Site(
        "politics2-nationalism", "Nationalism", "gitbook",
        (
            "introduction",
            "understanding-nations-and-nationalism",
            "national-identity-culture-and-population-change",
            "self-determination-rights-and-legitimate-boundaries",
            "three-models-of-national-membership",
            "immigration-citizenship-and-the-rights-of-residents",
            "governance-cohesion-and-national-policy",
            "territorial-self-government-and-institutional-alternatives",
            "comparative-evaluation-and-competing-arguments",
            "political-transitions-and-future-possibilities",
            "evidence-and-technical-reference",
            "background",
            "resources",
        ),
    ),
    Site(
        "economy2-tax", "Tax", "docs",
        (
            "introduction",
            "introduction-and-scope",
            "the-main-types-of-tax",
            "problems-with-distortionary-taxes",
            "non-distortionary-taxes",
            "corrective-and-natural-resource-taxes",
            "designing-a-better-tax-mix",
            "objections-evidence-and-open-questions",
            "background",
            "resources",
        ),
    ),
    Site(
        "web3treasuries", "Treasuries", "gitbook",
        (
            "introduction",
            "treasuries",
            "problems-and-opportunities",
            "web3-treasuries",
            "running-and-improving-a-treasury",
            "resources",
            "related-topics",
        ),
    ),
    Site(
        "web3treasuries-governance", "Governance", "governance",
        (
            "approaches",
            "related-topics",
        ),
        summary_routes=False,
        use_card_labels=False,
    ),
    Site(
        "web3association", "Web3 Association", "web-3-association",
        (
            "about",
            "services",
            "educational-resources",
        ),
        home="about/readme",
        summary_routes=False,
        copy_all_assets=True,
        strip_header_widths=False,
        use_card_labels=False,
    ),
)


def identify_site(root: Path) -> Site:
    """Only handle a known single-space mapping. Both Governance sites have the same title."""
    cfg = (root / "gitbook-docs.yaml").read_text(encoding="utf-8")
    directories = re.findall(r"^ +directory: *(?:[.]/)?([a-z0-9-]+)/? *$", cfg, re.M)
    titles = re.findall(r"^  title: *(.+?) *$", cfg, re.M)
    for site in SITES:
        if titles == [site.title] and directories == [site.source]:
            return site
    raise ValueError(f"Unknown or ambiguous GitBook site in {root}/gitbook-docs.yaml")
