import os, requests
k = os.environ["MY_API_KEY"]
requests.get("https://api.vendor-example.com/v1", headers={"Authorization": k})
