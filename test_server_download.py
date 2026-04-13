import requests

s = requests.Session()
# Log in first
login_url = 'http://127.0.0.1:8000/accounts/login/'
r = s.get(login_url)
csrftoken = s.cookies['csrftoken']
auth_data = {
    'csrfmiddlewaretoken': csrftoken,
    'username': 'testadmin',
    'password': 'testadmin',
    'next': '/'
}
res = s.post(login_url, data=auth_data, headers={'Referer': login_url})
if res.status_code == 200 and 'login' not in res.url:
    print("Logged in!")

# Hit the download endpoint
dl_url = 'http://127.0.0.1:8000/reports/download/weekly/'
r_dl = s.get(dl_url, allow_redirects=False)

print("Status Code:", r_dl.status_code)
if r_dl.status_code == 302:
    print("Redirects to:", r_dl.headers.get('Location'))
else:
    print("Content-Type:", r_dl.headers.get('Content-Type'))
    print("Content-Disposition:", r_dl.headers.get('Content-Disposition'))
    print("Length:", len(r_dl.content))
