from dcfa.geocode import judge

ROW = {"street": "13775 McLearen Road", "zip": "20171", "locality": "Fairfax Co."}
OK = {"match": "Match", "exactness": "Exact", "state": "51", "county": "059",
      "matched": "13775 MCLEAREN RD, HERNDON, VA, 20171"}


def test_confident_match():
    assert judge(ROW, OK) == (True, "ok (Exact)")


def test_rejections():
    assert not judge(ROW, {**OK, "match": "No_Match"})[0]
    assert judge(ROW, {**OK, "matched": "13700 MCLEAREN RD, HERNDON, VA, 20171"})[1] == \
        "house number differs"
    assert judge(ROW, {**OK, "county": "153"})[1].startswith("county")
    assert judge(ROW, {**OK, "matched": "13775 MCLEAREN RD, HERNDON, VA, 20170"})[1] == \
        "zip differs"
