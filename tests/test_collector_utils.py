from app.collector.collect import classify, reg_domain


def test_reg_domain_multi_part_suffix():
    assert reg_domain("www.bbc.co.uk") == "bbc.co.uk"


def test_classify():
    assert classify("Privacy Policy", "https://x.com/privacy") == "privacy_policy"
    assert classify("Terms of use", "https://x.com/t") == "terms"
    assert classify("About", "https://x.com/about") == ""