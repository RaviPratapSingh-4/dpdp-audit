from app.collector.consent import ACCEPT_RE, REJECT_RE
from app.collector.trackers import classify_host


def test_buttons():
    assert ACCEPT_RE.match("Accept all")
    assert REJECT_RE.match("Reject all")
    assert not REJECT_RE.match("Accept")
    assert not ACCEPT_RE.match("Accept the terms of the privacy policy")


def test_trackers():
    assert classify_host("securepubads.g.doubleclick.net") == "advertising"
    assert classify_host("static.bbci.co.uk") is None
    assert classify_host("notdoubleclick.net") is None

