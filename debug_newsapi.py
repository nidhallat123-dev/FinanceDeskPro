import os
import requests
from dotenv import load_dotenv

load_dotenv()
key = os.getenv('NEWS_API_KEY')
print('NEWS_API_KEY:', key)
url = f'https://newsapi.org/v2/everything?q=EUR&apiKey={key}'
resp = requests.get(url, timeout=10)
print('status', resp.status_code)
print(resp.text)
