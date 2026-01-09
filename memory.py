"""
Управление памятью диалогов.
Хранит историю сообщений для каждого пользователя.
"""
from typing import Dict, List, Optional
from collections import defaultdict
import json
from pathlib import Path


class MemoryManager:
    """
    Менеджер памяти для хранения истории диалогов.
    Хранит последние N сообщений для каждого чата.
    """
    
    def __init__(self, max_messages: int = 5, storage_file: Optional[str] = None):
        """
        Инициализация менеджера памяти.
        
        Args:
            max_messages: Максимальное количество сообщений в памяти
            storage_file: Путь к файлу для сохранения (опционально)
        """
        self.max_messages = max_messages
        self.storage_file = storage_file
        # Словарь: chat_id -> список сообщений
        self.messages: Dict[int, List[Dict[str, str]]] = defaultdict(list)
        # Словарь: chat_id -> текущий режим (prompt key)
        self.modes: Dict[int, str] = {}
        
        # Загружаем данные из файла, если он существует
        if storage_file:
            self.load_from_file()
    
    def add_message(self, chat_id: int, role: str, content: str):
        """
        Добавляет сообщение в память для указанного чата.
        
        Args:
            chat_id: ID чата
            role: Роль отправителя ('user' или 'assistant')
            content: Текст сообщения
        """
        message = {"role": role, "content": content}
        self.messages[chat_id].append(message)
        
        # Ограничиваем количество сообщений
        if len(self.messages[chat_id]) > self.max_messages * 2:  # *2 потому что user + assistant
            # Оставляем только последние N пар сообщений
            self.messages[chat_id] = self.messages[chat_id][-self.max_messages * 2:]
        
        # Сохраняем в файл, если указан
        if self.storage_file:
            self.save_to_file()
    
    def get_messages(self, chat_id: int) -> List[Dict[str, str]]:
        """
        Возвращает историю сообщений для указанного чата.
        
        Args:
            chat_id: ID чата
            
        Returns:
            Список сообщений в формате [{"role": "...", "content": "..."}, ...]
        """
        return self.messages[chat_id].copy()
    
    def clear_memory(self, chat_id: int):
        """
        Очищает память для указанного чата.
        
        Args:
            chat_id: ID чата
        """
        if chat_id in self.messages:
            self.messages[chat_id] = []
        if self.storage_file:
            self.save_to_file()
    
    def set_mode(self, chat_id: int, mode: str):
        """
        Устанавливает режим (промпт) для указанного чата.
        
        Args:
            chat_id: ID чата
            mode: Ключ режима из prompts.json
        """
        self.modes[chat_id] = mode
        if self.storage_file:
            self.save_to_file()
    
    def get_mode(self, chat_id: int, default_mode: str) -> str:
        """
        Возвращает текущий режим для указанного чата.
        
        Args:
            chat_id: ID чата
            default_mode: Режим по умолчанию, если режим не установлен
            
        Returns:
            Ключ режима
        """
        return self.modes.get(chat_id, default_mode)
    
    def save_to_file(self):
        """Сохраняет данные в JSON файл."""
        if not self.storage_file:
            return
        
        data = {
            "messages": {str(k): v for k, v in self.messages.items()},
            "modes": {str(k): v for k, v in self.modes.items()}
        }
        
        try:
            with open(self.storage_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Ошибка при сохранении памяти: {e}")
    
    def load_from_file(self):
        """Загружает данные из JSON файла."""
        if not self.storage_file or not Path(self.storage_file).exists():
            return
        
        try:
            with open(self.storage_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.messages = {
                    int(k): v for k, v in data.get("messages", {}).items()
                }
                self.modes = {
                    int(k): v for k, v in data.get("modes", {}).items()
                }
        except Exception as e:
            print(f"Ошибка при загрузке памяти: {e}")
