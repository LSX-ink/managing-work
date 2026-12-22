"""20 Dec 2026: a council site, one city's page of a multi-city chain and a motor-group domain were all claimed."""
from hq.premium.prescreen import quick_hold, url_hold


def test_council_site_is_held():
    assert "government" in url_hold("https://www.miamibeachfl.gov/")


def test_city_page_of_chain_is_held():
    assert "city" in url_hold("https://reliantpest.com/tomball-tx/?utm_source=google")


def test_motor_group_domain_is_held():
    assert "group" in url_hold("http://www.beaconmotorgroup.ie/")


def test_brand_dealer_inc_is_held():
    assert quick_hold("Toyota Mabolo Cebu, Inc.", "https://www.toyotamabolo.com/")


def test_small_businesses_pass():
    assert not quick_hold("Arsova Salon", "https://www.arsova.com/")
    assert not quick_hold("Joe Plumbing", "https://joeplumbing.com/services/")
    assert not url_hold("https://bluegov.com/")
