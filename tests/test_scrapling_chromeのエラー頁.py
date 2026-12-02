from scrapling_net import fetch as sf


def test_chromeのエラー頁を当てる():
    html = '<html><body class="neterror"><div id="main-frame-error">buzzmothers.com からの応答時間が長すぎます。 ERR_CONNECTION_TIMED_OUT</div></body></html>'
    assert sf._chromeのエラーページか(html) == "ERR_CONNECTION_TIMED_OUT"


def test_普通の頁は当てない():
    html = "<html><body><p>ERR_CONNECTION_TIMED_OUT というエラーの解説記事</p></body></html>"
    assert sf._chromeのエラーページか(html) == ""


def test_印だけで番号が無くても当てる():
    assert sf._chromeのエラーページか('<div id="main-frame-error"></div>') == "neterror"
