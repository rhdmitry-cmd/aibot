"""
Главный файл Telegram-бота с поддержкой OpenAI API.
Использует aiogram 3.x для работы с Telegram API.
"""
import asyncio
import logging
import base64
import io
import sys
from concurrent.futures import ThreadPoolExecutor
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import InlineKeyboardBuilder
from openai import OpenAI

import config
from memory import MemoryManager

# Настройка event loop для Windows (исправляет проблему с таймаутами)
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
# Используем стандартную сессию, но с увеличенным таймаутом
bot = Bot(
    token=config.TELEGRAM_BOT_TOKEN,
    # Увеличенный таймаут для Windows (в секундах)
    request_timeout=60.0
)
dp = Dispatcher(storage=MemoryStorage())

# Инициализация менеджера памяти
memory = MemoryManager(
    max_messages=config.MAX_MESSAGES_IN_MEMORY,
    storage_file="memory.json"
)

# Инициализация OpenAI клиента
openai_client = OpenAI(
    api_key=config.OPENAI_API_KEY,
    base_url=config.OPENAI_BASE_URL,
)

# Executor для выполнения синхронных операций OpenAI
executor = ThreadPoolExecutor(max_workers=5)

# Загрузка промптов
prompts_data = config.load_prompts()
default_prompt = prompts_data["default_prompt"]
prompts = prompts_data["prompts"]


# Состояния для FSM (Finite State Machine)
class ModeSelection(StatesGroup):
    """Состояние выбора режима."""
    waiting_for_mode = State()


# ==================== HANDLERS ====================

@dp.message(CommandStart())
async def cmd_start(message: Message):
    """Обработчик команды /start."""
    logger.info("=" * 60)
    logger.info(f"🔥🔥🔥 ОБРАБОТЧИК START ВЫЗВАН для пользователя {message.chat.id} 🔥🔥🔥")
    logger.info(f"Текст сообщения: {message.text}")
    logger.info(f"Chat ID: {message.chat.id}, Chat Type: {message.chat.type}")
    logger.info("=" * 60)
    try:
        current_mode = memory.get_mode(message.chat.id, default_prompt)
        logger.info(f"Текущий режим для пользователя {message.chat.id}: {current_mode}")
        mode_name = prompts.get(current_mode, prompts[default_prompt])['name']
        logger.info(f"Название режима: {mode_name}")
        
        welcome_text = (
            "👋 Привет! Я AI-ассистент на базе OpenAI.\n\n"
            "Доступные команды:\n"
            "• /mode - выбрать режим работы\n"
            "• /reset - очистить историю диалога\n"
            "• /image <описание> - сгенерировать изображение\n"
            "• Просто напиши мне сообщение, и я отвечу!\n\n"
            f"Текущий режим: {mode_name}"
        )
        # Отправляем сообщение с retry логикой
        try:
            await message.answer(welcome_text)
            logger.info(f"✅ Ответ отправлен пользователю {message.chat.id}")
        except Exception as send_error:
            logger.error(f"Ошибка при отправке сообщения: {send_error}")
            # Пробуем еще раз
            try:
                await asyncio.sleep(1)
                await message.answer(welcome_text)
                logger.info(f"✅ Ответ отправлен пользователю {message.chat.id} (повторная попытка)")
            except Exception as retry_error:
                logger.error(f"Ошибка при повторной отправке: {retry_error}")
                raise
    except Exception as e:
        logger.error(f"❌ Ошибка в cmd_start: {e}", exc_info=True)
        try:
            await message.answer(f"❌ Произошла ошибка при обработке команды: {str(e)}")
        except:
            pass  # Если не удалось отправить даже сообщение об ошибке


@dp.message(Command("reset"))
async def cmd_reset(message: Message):
    """Обработчик команды /reset - очищает память диалога."""
    memory.clear_memory(message.chat.id)
    await message.answer("✅ История диалога очищена!")


@dp.message(Command("image"))
async def cmd_image(message: Message):
    """Обработчик команды /image - генерирует изображение по описанию."""
    # Получаем описание из команды
    command_text = message.text or ""
    parts = command_text.split(maxsplit=1)
    
    if len(parts) < 2:
        await message.answer(
            "❌ Пожалуйста, укажите описание изображения.\n\n"
            "Пример использования:\n"
            "/image Стеклянная бутылка, внутри которой плывет корабль посреди шторма"
        )
        return
    
    prompt = parts[1]
    
    # Показываем индикатор загрузки
    await bot.send_chat_action(message.chat.id, "upload_photo")
    
    try:
        logger.info(f"Генерация изображения для пользователя {message.chat.id}: {prompt[:50]}...")
        
        # Генерируем изображение (в executor, чтобы не блокировать event loop)
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            executor,
            lambda: openai_client.images.generate(
                model="gpt-image-1",
                prompt=prompt
            )
        )
        
        # Получаем base64 изображение
        image_base64 = result.data[0].b64_json
        image_bytes = base64.b64decode(image_base64)
        
        # Создаем файл для отправки
        image_file = BufferedInputFile(
            file=image_bytes,
            filename="generated_image.png"
        )
        
        # Отправляем изображение пользователю
        await message.answer_photo(
            photo=image_file,
            caption=f"🎨 Изображение по запросу: {prompt}"
        )
        
        logger.info(f"✅ Изображение успешно сгенерировано и отправлено пользователю {message.chat.id}")
        
    except Exception as e:
        logger.error(f"❌ Ошибка при генерации изображения: {e}", exc_info=True)
        await message.answer(
            f"❌ Произошла ошибка при генерации изображения.\n"
            f"Ошибка: {str(e)}\n\n"
            f"Попробуйте еще раз или измените описание."
        )


@dp.message(Command("mode"))
async def cmd_mode(message: Message, state: FSMContext):
    """Обработчик команды /mode - показывает список режимов."""
    try:
        builder = InlineKeyboardBuilder()
        
        # Получаем текущий режим один раз
        current_mode = memory.get_mode(message.chat.id, default_prompt)
        
        # Создаем кнопки для каждого режима
        for key, prompt_info in prompts.items():
            prefix = "✅ " if key == current_mode else ""
            builder.button(
                text=f"{prefix}{prompt_info['name']}",
                callback_data=f"mode_{key}"
            )
        
        builder.adjust(1)  # По одной кнопке в ряд
        
        # Формируем текст без Markdown (простой текст)
        text = "🎯 Выберите режим работы:\n\n"
        for key, prompt_info in prompts.items():
            marker = "👉 " if key == current_mode else "  "
            text += f"{marker}{prompt_info['name']}\n"
            text += f"   {prompt_info['description']}\n\n"
        
        await message.answer(text, reply_markup=builder.as_markup())
        logger.info(f"✅ Команда /mode обработана для пользователя {message.chat.id}")
    except Exception as e:
        logger.error(f"❌ Ошибка в cmd_mode: {e}", exc_info=True)
        await message.answer("❌ Произошла ошибка при отображении режимов.")


@dp.callback_query(F.data.startswith("mode_"))
async def process_mode_selection(callback: CallbackQuery):
    """Обработчик выбора режима через inline-кнопку."""
    mode_key = callback.data.split("_", 1)[1]
    
    if mode_key not in prompts:
        await callback.answer("❌ Неизвестный режим!", show_alert=True)
        return
    
    # Устанавливаем режим для пользователя
    memory.set_mode(callback.message.chat.id, mode_key)
    
    prompt_info = prompts[mode_key]
    
    # Проверяем, что сообщение существует
    if callback.message:
        try:
            await callback.message.edit_text(
                f"✅ Режим изменен на: {prompt_info['name']}\n\n"
                f"{prompt_info['description']}"
            )
        except Exception as e:
            logger.error(f"Ошибка при редактировании сообщения: {e}")
            await callback.message.answer(
                f"✅ Режим изменен на: {prompt_info['name']}\n\n"
                f"{prompt_info['description']}"
            )
    await callback.answer()


@dp.message(F.text)
async def handle_message(message: Message):
    """Обработчик всех текстовых сообщений (кроме команд)."""
    logger.info(f"📨 Получено сообщение в handle_message: text='{message.text}', chat_id={message.chat.id}")
    
    # Пропускаем команды - проверяем, что текст не начинается с "/"
    if message.text and message.text.startswith("/"):
        logger.info(f"⏭️ Пропущена команда: {message.text} (обрабатывается отдельным обработчиком)")
        return
    
    chat_id = message.chat.id
    user_text = message.text
    
    if not user_text:
        return
    
    logger.info(f"✅ Получено обычное сообщение от пользователя {chat_id}: {user_text[:50]}...")
    
    # Показываем индикатор печати
    await bot.send_chat_action(chat_id, "typing")
    
    try:
        # Получаем текущий режим пользователя
        current_mode = memory.get_mode(chat_id, default_prompt)
        system_prompt = prompts[current_mode]["system_prompt"]
        
        # Получаем историю сообщений
        history = memory.get_messages(chat_id)
        
        # Формируем список сообщений для OpenAI
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_text})
        
        # Отправляем запрос в OpenAI (в executor, чтобы не блокировать event loop)
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            executor,
            lambda: openai_client.chat.completions.create(
                model=config.OPENAI_MODEL,
                messages=messages,
                temperature=0.7,
            )
        )
        
        assistant_response = response.choices[0].message.content
        
        # Сохраняем сообщения в память
        memory.add_message(chat_id, "user", user_text)
        memory.add_message(chat_id, "assistant", assistant_response)
        
        # Отправляем ответ пользователю с retry логикой
        try:
            await message.answer(assistant_response)
        except Exception as send_error:
            logger.error(f"Ошибка при отправке ответа: {send_error}")
            # Пробуем еще раз
            try:
                await asyncio.sleep(1)
                await message.answer(assistant_response)
            except Exception as retry_error:
                logger.error(f"Ошибка при повторной отправке ответа: {retry_error}")
                raise
        
    except Exception as e:
        logger.error(f"Ошибка при обработке сообщения: {e}", exc_info=True)
        try:
            await message.answer(
                "❌ Произошла ошибка при обработке вашего запроса. "
                "Попробуйте позже или обратитесь к администратору."
            )
        except:
            pass  # Если не удалось отправить сообщение об ошибке


# ==================== MAIN ====================

async def main():
    """Главная функция для запуска бота."""
    logger.info("=" * 50)
    logger.info("Запуск бота...")
    logger.info("=" * 50)
    
    # Проверяем наличие промптов
    if not prompts:
        logger.error("Промпты не загружены!")
        return
    
    logger.info(f"✅ Загружено режимов: {len(prompts)}")
    logger.info(f"✅ Режим по умолчанию: {default_prompt}")
    logger.info(f"✅ Telegram Bot Token: {config.TELEGRAM_BOT_TOKEN[:10]}...")
    logger.info(f"✅ OpenAI API Key: {config.OPENAI_API_KEY[:10]}...")
    
    # Проверяем регистрацию обработчиков
    logger.info("✅ Обработчики зарегистрированы:")
    logger.info(f"   - CommandStart (/)")
    logger.info(f"   - Command (/reset)")
    logger.info(f"   - Command (/mode)")
    logger.info(f"   - Text messages")
    
    # Запускаем бота
    logger.info("=" * 50)
    logger.info("Бот запущен и ожидает сообщения...")
    logger.info("=" * 50)
    logger.info(f"Bot info: {await bot.get_me()}")
    logger.info("Начинаем polling...")
    try:
        await dp.start_polling(bot, skip_updates=True, allowed_updates=["message", "callback_query"])
    except Exception as e:
        logger.error(f"Ошибка при polling: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем.")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
