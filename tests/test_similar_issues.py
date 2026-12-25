from ai.similar_issues import HashingEmbedder, IssueIndex


def build():
    ix = IssueIndex(HashingEmbedder())
    ix.upsert_many([
        {"issue_id": "a", "organization_id": "k", "project_id": "p1", "title": "Duplicate payments to vendors", "condition": "The same invoice number was paid twice."},
        {"issue_id": "b", "organization_id": "k", "project_id": "p1", "title": "Leavers keep system access", "condition": "Employees stayed active after leaving."},
        {"issue_id": "c", "organization_id": "k", "project_id": "p2", "title": "Duplicate invoices paid", "condition": "Same invoice paid more than once."},
        {"issue_id": "x", "organization_id": "blue", "project_id": "p9", "title": "Duplicate payments to vendors", "condition": "The same invoice number was paid twice."},
    ])  # fmt: skip
    return ix


def search(ix, **kw):
    args = dict(title="Duplicate invoices paid", condition="Same invoice paid twice", organization_id="k",
                visible_project_ids={"p1", "p2"})  # fmt: skip
    return ix.search(**{**args, **kw})


def test_ranks_the_matching_issue_first_with_scores():
    hits = search(build())
    assert hits[0].issue_id in {"a", "c"} and hits[0].score > hits[-1].score


def test_other_organizations_are_never_returned():
    assert "x" not in [h.issue_id for h in search(build(), visible_project_ids={"p1", "p2", "p9"})]


def test_only_visible_projects_are_searched():
    assert {h.issue_id for h in search(build(), visible_project_ids={"p1"})} <= {"a", "b"}


def test_the_issue_itself_is_excluded_and_k_is_respected():
    ix = build()
    assert "a" not in [h.issue_id for h in search(ix, exclude_issue_id="a")]
    assert len(search(ix, k=1)) == 1


def test_min_score_filters():
    assert search(build(), min_score=0.99) == []
