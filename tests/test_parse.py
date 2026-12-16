import sys; sys.path.insert(0, ".")
from crawler import parse
html = """<h1>Barg-i Sabz 7</h1><p>Play (Shur) (00:10 - 02:00) <b>Musicians:</b> Sample Player (Tar) ; Other (Nei)
<b>Poet of poem sung (Avaz):</b> Sample Poet (Ghazal) <b>First hemstitch of the poem sung (Avaz):</b> secret words</p>
<p>Play (02:00 - 02:30) <b>Announcers:</b> Someone</p>"""
p = parse(html, 1)
assert (p["series"], p["number"], len(p["segments"])) == ("Barg-i Sabz", "7", 2)
assert p["segments"][0]["people"][0] == {"name": "Sample Player", "role": "musician", "instrument": "Tar"}
assert p["segments"][0]["people"][2]["form"] == "Ghazal"
assert "secret" not in str(p)
print("ok")
