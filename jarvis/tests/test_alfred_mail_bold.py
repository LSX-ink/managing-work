import alfred_mail


def test_bold_lines_get_an_html_part_and_plain_text_loses_the_stars():
    body = "Hi,\n\nWe build websites.\n\n**If you don't like our services, you can unsubscribe.**\n\nSee https://kineticwebdesigns.co.uk"
    text, html = alfred_mail.plain_and_html(body)
    assert "**" not in text and "If you don't like our services, you can unsubscribe." in text
    assert "<b>If you don&#x27;t like our services, you can unsubscribe.</b>" in html
    assert '<a href="https://kineticwebdesigns.co.uk">' in html


def test_no_stars_stays_plain():
    assert alfred_mail.plain_and_html("Hi,\n\nThanks") == ("Hi,\n\nThanks", None)
