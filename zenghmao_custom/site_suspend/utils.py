import frappe
from werkzeug.exceptions import HTTPException
from werkzeug.wrappers import Response


SUSPEND_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Service Temporarily Unavailable</title>
<style>
  body{font-family:sans-serif;background:#1a1a1a;color:#fff;display:flex;
  align-items:center;justify-content:center;height:100vh;margin:0;text-align:center}
  .box{max-width:500px;padding:40px}
  h1{color:#e74c3c;font-size:26px}
  p{color:#ccc;font-size:16px;line-height:1.6}
</style>
</head>
<body>
<div class="box">
<h1>&#9888; Service Temporarily Unavailable</h1>
<p>The Service Level Agreement (SLA) for this system has expired and is currently pending renewal.</p>
<p>Please contact your service provider to renew the agreement and restore access.</p>
</div>
</body>
</html>"""


class SiteSuspended(HTTPException):
    code = 402

    def get_response(self, environ=None, scope=None):
        return Response(SUSPEND_HTML, status=402, content_type="text/html")


def check_suspension():
    """Runs before every request (web pages + API calls)."""
    if frappe.conf.get("suspended"):
        raise SiteSuspended()