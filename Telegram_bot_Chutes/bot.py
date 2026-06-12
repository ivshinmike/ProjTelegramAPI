import aiohttp
import asyncio
import json
import telebot
import os
import sys
from config import CHUTES_API_TOKEN, TELEGRAM_BOT_TOKEN, CHUTES_API_URL

# Инициализация бота
bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)

# Системный промпт
SYSTEM_PROMPT = "Ты вежливый и профессиональный личный помощник, работающий в Telegram."


async def send_to_chutes(user_message: str) -> str:
    """
    Отправляет сообщение пользователя в Chutes API к модели DeepSeek
    и возвращает полный ответ.
    
    Args:
        user_message: Текстовое сообщение от пользователя
        
    Returns:
        str: Ответ от модели DeepSeek
    """
    api_token = CHUTES_API_TOKEN
    
    if not api_token:
        return "Ошибка: CHUTES_API_TOKEN не установлен в переменных окружения."
    
    headers = {
        "Authorization": "Bearer " + api_token,
        "Content-Type": "application/json"
    }
    
    body = {
        "model": "deepseek-ai/DeepSeek-R1-0528",
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": user_message
            }
        ],
        "stream": True,
        "max_tokens": 1024,
        "temperature": 0.7
    }
    
    full_response = ""
    
    # Используем URL из конфигурации
    possible_urls = [
        CHUTES_API_URL,
    ]
    
    # Убираем дубликаты, сохраняя порядок
    urls_to_try = []
    for url in possible_urls:
        if url not in urls_to_try:
            urls_to_try.append(url)
    
    last_error = None
    
    try:
        for api_url in urls_to_try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    api_url,
                    headers=headers,
                    json=body
                ) as response:
                    if response.status == 200:
                        # Успешное подключение, читаем поток
                        # Читаем поток построчно с буферизацией
                        # response.content возвращает байты произвольного размера
                        buffer = b""
                        async for chunk in response.content:
                            # Пропускаем пустые чанки
                            if not chunk:
                                continue
                            
                            # Преобразуем в bytes, если нужно
                            if isinstance(chunk, bytes):
                                chunk_bytes = chunk
                            elif isinstance(chunk, bytearray):
                                chunk_bytes = bytes(chunk)
                            elif isinstance(chunk, str):
                                # Если уже строка, преобразуем в bytes
                                chunk_bytes = chunk.encode('utf-8', errors='replace')
                            else:
                                # Пытаемся преобразовать в bytes
                                try:
                                    chunk_bytes = bytes(chunk) if chunk else b""
                                except (TypeError, ValueError):
                                    continue
                                if not chunk_bytes:
                                    continue
                            
                            # Добавляем в буфер
                            buffer += chunk_bytes
                            
                            # Обрабатываем полные строки (до \n) из буфера
                            while b"\n" in buffer:
                                line_bytes, buffer = buffer.split(b"\n", 1)
                                
                                if not line_bytes:
                                    continue
                                
                                # Безопасное декодирование с заменой невалидных символов
                                try:
                                    line = line_bytes.decode("utf-8", errors="replace").strip()
                                except Exception:
                                    # Если даже с errors="replace" не получилось, пропускаем
                                    continue
                                
                                if not line:
                                    continue
                                
                                if line.startswith("data: "):
                                    data = line[6:].strip()
                                    if data == "[DONE]":
                                        break
                                    
                                    if not data:
                                        continue
                                    
                                    try:
                                        chunk_data = json.loads(data)
                                        if "choices" in chunk_data and len(chunk_data["choices"]) > 0:
                                            delta = chunk_data["choices"][0].get("delta", {})
                                            content = delta.get("content", "")
                                            if content:
                                                full_response += content
                                    except (json.JSONDecodeError, KeyError, TypeError):
                                        continue
                                    except Exception as e:
                                        print(f"Error parsing chunk: {e}")
                                        continue
                        # Если дошли сюда, значит успешно прочитали поток
                        break
                    elif response.status == 404:
                        # Пробуем следующий URL
                        try:
                            error_text = await response.text(encoding='utf-8', errors='replace')
                            last_error = f"404 - {error_text}"
                        except Exception:
                            last_error = f"404 - Not Found"
                        continue
                    else:
                        # Другая ошибка, возвращаем её
                        try:
                            error_text = await response.text(encoding='utf-8', errors='replace')
                        except Exception:
                            error_text = f"HTTP {response.status}"
                        return f"Ошибка API: {response.status} - {error_text}"
        else:
            # Если все URL не сработали
            return f"Не удалось подключиться к Chutes API. Последняя ошибка: {last_error}. Проверьте CHUTES_API_URL в .env файле или укажите правильный URL в документации Chutes."
    except aiohttp.ClientError as e:
        return f"Ошибка соединения с API: {str(e)}"
    except Exception as e:
        return f"Неожиданная ошибка: {str(e)}"
    
    return full_response if full_response else "Не удалось получить ответ от модели."


@bot.message_handler(func=lambda message: True, content_types=['text'])
def handle_message(message):
    """
    Обработчик текстовых сообщений от пользователя.
    Отправляет сообщение в Chutes API и возвращает ответ пользователю.
    """
    user_text = message.text
    
    # Показываем, что бот печатает
    bot.send_chat_action(message.chat.id, 'typing')
    
    # Получаем ответ от DeepSeek через Chutes API
    try:
        # Запускаем асинхронную функцию в синхронном контексте
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        response = loop.run_until_complete(send_to_chutes(user_text))
        loop.close()
    except Exception as e:
        response = f"Произошла ошибка при обработке запроса: {str(e)}"
    
    # Отправляем ответ пользователю
    bot.reply_to(message, response)


def main():
    """Запуск бота"""
    # Проверка на множественный запуск
    lock_file = "bot.lock"
    if os.path.exists(lock_file):
        print("Ошибка: Бот уже запущен! Удалите файл bot.lock если уверены, что бот не работает.")
        sys.exit(1)
    
    # Создаем файл блокировки
    try:
        with open(lock_file, 'w') as f:
            f.write(str(os.getpid()))
    except Exception as e:
        print(f"Не удалось создать файл блокировки: {e}")
    
    # Удаляем файл блокировки при выходе
    try:
        if not TELEGRAM_BOT_TOKEN:
            print("Ошибка: TELEGRAM_BOT_TOKEN не установлен в переменных окружения.")
            if os.path.exists(lock_file):
                os.remove(lock_file)
            return
        
        if not CHUTES_API_TOKEN:
            print("Ошибка: CHUTES_API_TOKEN не установлен в переменных окружения.")
            if os.path.exists(lock_file):
                os.remove(lock_file)
            return
        
        print("Бот запущен и готов к работе!")
        try:
            bot.infinity_polling(none_stop=True, interval=0, timeout=20)
        except KeyboardInterrupt:
            print("\nОстановка бота...")
        except Exception as e:
            print(f"Ошибка при работе бота: {e}")
            print("Убедитесь, что не запущено несколько экземпляров бота одновременно.")
    finally:
        # Удаляем файл блокировки при выходе
        if os.path.exists(lock_file):
            try:
                os.remove(lock_file)
            except:
                pass


if __name__ == "__main__":
    main()

