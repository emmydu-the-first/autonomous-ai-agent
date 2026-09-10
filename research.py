import requests
from gnews import GNews

TARGET_NICHE = "personal finance tips"

def fetch_daily_demand() -> str:
    """Scrapes news and Reddit to pick high-demand topics."""
    ideas = []
    
    # 1. Scrape Google News
    try:
        google_news = GNews(language='en', country='US', max_results=2)
        news = google_news.get_news(TARGET_NICHE)
        for item in news:
            ideas.append(item['title'])
    except Exception as e:
        print(f"GNews error: {e}")
        
    # 2. Scrape Top Reddit Demand
    try:
        url = "https://www.reddit.com/r/personalfinance/top/.json?t=day&limit=2"
        headers = {'User-Agent': 'Mozilla/5.0'}
        res = requests.get(url, headers=headers).json()
        for post in res['data']['children']:
            ideas.append(post['data']['title'])
    except Exception as e:
        print(f"Reddit error: {e}")

    if not ideas:
        return "3 simple habits to save $500 this month"
        
    return ideas[0]
