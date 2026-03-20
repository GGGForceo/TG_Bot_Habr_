import feedparser
from telegram import Bot
from telegram.error import TelegramError
import asyncio
import os
import hashlib
from bs4 import BeautifulSoup


TELEGRAM_BOT_TOKEN = ""
TELEGRAM_CHANNEL_ID = ""
CHECK_INTERVAL = 30
RSS_URL = "https://habr.com/ru/rss/all/all/"
SENT_ARTICLES_FILE = "sent_articles.txt"


def get_unique_id(article):
    if hasattr(article, 'id') and article.id:
        return article.id
    return hashlib.md5(article.link.encode()).hexdigest()


def get_habr_articles():
    return feedparser.parse(RSS_URL).entries


def clean_html(raw_html):
    """Очистка HTML тегов из текста и удаление 'Читать далее'"""
    soup = BeautifulSoup(raw_html, "html.parser")
    text = soup.get_text(separator='\n').strip()

    if "Читать далее" in text:
        text = text.split("Читать далее")[0].strip()
    return text


def format_message(article):
    author_link = f"https://habr.com/ru/users/{article.author}/" if article.author else "#"

    # Очищаем описание от HTML тегов и удаляем "Читать далее"
    description = clean_html(article.description) if article.description else "Нет описания."


    categories = []
    if hasattr(article, 'tags'):
        categories = [tag.term for tag in article.tags]
    elif hasattr(article, 'category'):
        if isinstance(article.category, list):
            categories = article.category
        else:
            categories = [article.category]

    categories_str = ""
    if categories:
        categories_str = "🏷️ <b>Теги:</b> " + ", ".join([f"#{cat.replace(' ', '_')}" for cat in categories]) + "\n\n"

    return (
        f"📰 <b>{article.title}</b>\n\n"
        f"{description}\n"
        f"\n{categories_str}"
        f"🔗 <a href='{article.link}'>Читать статью</a>\n"
        f"📅 <i>{article.published}</i>\n"
        f"✍️ <a href='{author_link}'><u>{article.author}</u></a>\n\n"
    )


def load_sent_articles():
    return set()  


def save_sent_article(article_id):
    with open(SENT_ARTICLES_FILE, 'a', encoding='utf-8') as f:
        f.write(article_id + "\n")


async def send_message_async(bot, article):
    article_id = get_unique_id(article)
    try:
        message = format_message(article)

        if len(message) > 4096: 
            part1 = message[:4000]
            part2 = message[4000:]
            await bot.send_message(
                chat_id=TELEGRAM_CHANNEL_ID,
                text=part1,
                parse_mode='HTML'
            )
            await asyncio.sleep(1)
            await bot.send_message(
                chat_id=TELEGRAM_CHANNEL_ID,
                text=part2,
                parse_mode='HTML'
            )
        else:
            await bot.send_message(
                chat_id=TELEGRAM_CHANNEL_ID,
                text=message,
                parse_mode='HTML'
            )
        print(f"Отправлена статья: {article.title}")
        save_sent_article(article_id)
    except TelegramError as e:
        print(f"Ошибка отправки: {e}")


async def main():

    if os.path.exists(SENT_ARTICLES_FILE):
        os.remove(SENT_ARTICLES_FILE)
        print("История отправок очищена!")

    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    sent_articles = set() 

    while True:
        print("\nПроверка новых статей...")
        try:
            articles = get_habr_articles()
            new_count = 0

            for article in articles:
                article_id = get_unique_id(article)
                if article_id not in sent_articles:
                    await send_message_async(bot, article)
                    sent_articles.add(article_id)
                    new_count += 1
                    await asyncio.sleep(5)

            print(f"Найдено новых: {new_count}") if new_count else print("Новых нет")

        except Exception as e:
            print(f"Ошибка: {e}")

        await asyncio.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    asyncio.run(main())
