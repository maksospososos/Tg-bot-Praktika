import asyncio
import logging
import json
import re
import os
from datetime import datetime, timedelta
from pathlib import Path

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    datefmt=DATE_FORMAT,
    handlers=[
        logging.FileHandler(LOG_DIR / f"test_bot_{datetime.now().strftime('%Y%m%d')}.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

TOKEN = 1;
ADMIN_USER_IDS = 1;

bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

RESULTS_DIR = Path("results")
RESULTS_DIR.mkdir(exist_ok=True)

class TestStates(StatesGroup):
    waiting_name = State()
    waiting_resume = State()
    test_active = State()
    waiting_text_answer = State()

user_data = {}
timer_tasks = {}

RESUME_LINK_RE = re.compile(
    r'^(https?://)?(www\.)?('
    r'hh\.ru|'
    r'yandex\.ru|yandex\.com|yadi\.sk|disk\.yandex|'
    r'drive\.google\.com|docs\.google\.com'
    r')',
    re.IGNORECASE
)

def is_valid_resume_link(text: str) -> bool:
    if not text:
        return False

    text = text.strip()

    url_patterns = [
        r'https?://',
        r'www\.',
        r'hh\.ru',
        r'yandex',
        r'google',
        r'drive',
        r'docs',
        r'disk',
        r'yadi\.sk'
    ]

    has_url_pattern = any(re.search(pattern, text, re.IGNORECASE) for pattern in url_patterns)

    if not has_url_pattern:
        return False

    if RESUME_LINK_RE.search(text):
        return True

    if re.match(r'https?://', text, re.IGNORECASE):
        valid_domains = ['hh.ru', 'yandex', 'google', 'yadi.sk']
        if any(domain in text.lower() for domain in valid_domains):
            return True

    return False

def save_user_result_to_file(user_id: int, data: dict):
    try:
        result_file = RESULTS_DIR / f"result_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"Результат пользователя {user_id} сохранен в файл: {result_file}")
        return result_file
    except Exception as e:
        logger.error(f"Ошибка сохранения результата пользователя {user_id} в файл: {e}")
        return None

questions = [
    {'num': 1, 'text': 'Одиннадцатый месяц года - это:', 'options': ['октябрь', 'май', 'ноябрь', 'февраль'], 'type': 'choice'},
    {'num': 2, 'text': '«СУРОВЫЙ» является противоположным по значению слову', 'options': ['резкий', 'строгий', 'мягкий', 'жесткий', 'неподатливый'], 'type': 'choice'},
    {'num': 3, 'text': 'Какое из приведенных слов отлично от других?', 'options': ['определенный', 'сомнительный', 'уверенный', 'доверие', 'верный'], 'type': 'choice'},
    {'num': 4, 'text': 'Сокращение «н.э.» означает «нашей эры»?', 'options': ['ДА', 'НЕТ'], 'type': 'choice'},
    {'num': 5, 'text': 'Какое из следующих слов отлично от других?', 'options': ['петь', 'звонить', 'болтать', 'слушать', 'говорить'], 'type': 'choice'},
    {'num': 6, 'text': 'Слово БЕЗУКОРИЗНЕННЫЙ является противоположным по своему значению слову', 'options': ['незапятнанный', 'непристойный', 'неподкупный', 'невинный', 'классический'], 'type': 'choice'},
    {'num': 7, 'text': 'Какое из приведенных ниже слов относится к слову ЖЕВАТЬ как ОБОНЯНИЕ к НОС?', 'options': ['сладкий', 'язык', 'запах', 'зубы', 'чистый'], 'type': 'choice'},
    {'num': 8, 'text': 'Сколько из приведенных ниже пар слов являются полностью идентичными:\n\nSharp M. G.          Sharp M. G.\nFiider E. H.           Fieider E. H.\nConner M. G.          Connor M. G.\nWoemen O. W.         Woesnen O. W.\nSoberquisl B. R.    Soberquisl P. R.', 'options': ['0', '1', '2', '3', '4'], 'type': 'choice'},
    {'num': 9, 'text': '«ЯСНЫЙ» является противоположным по смыслу слову:', 'options': ['очевидный', 'явный', 'недвусмысленный', 'отчетливый', 'тусклый'], 'type': 'choice'},
    {'num': 10, 'text': 'Предприниматель купил несколько подержанных автомобилей за 35000 долларов, а продал их за 55000, заработав на этом 500 долларов за автомобиль. Сколько автомобилей он продал?', 'options': ['40', '44', '50', '60', '70'], 'type': 'choice'},
    {'num': 11, 'text': 'Слова СТУК и СТОК имеют:', 'options': ['сходное значение', 'противоположное', 'ни сходное, ни противоположное'], 'type': 'choice'},
    {'num': 12, 'text': 'Три лимона стоят 45 рублей, сколько стоит 1,5 дюжины?', 'type': 'text'},
    {'num': 13, 'text': 'Сколько из этих 6 пар чисел являются полностью одинаковыми:\n\n5296         5296\n69686       66986\n834426     834426\n7354256   7354256\n61197172 61197172\n83238234 83238324', 'options': ['0', '1', '2', '3', '4'], 'type': 'choice'},
    {'num': 14, 'text': '«БЛИЗКИЙ» является противоположным слову:', 'options': ['дружеский', 'приятельский', 'чужой', 'родной', 'иной'], 'type': 'choice'},
    {'num': 15, 'text': 'Какое число является наименьшим?\n\n6     0,7     9     36     0,31     5', 'options': ['6', '0.7', '9', '36', '0.31'], 'type': 'choice'},
    {'num': 16, 'text': 'Расставьте предлагаемые ниже слова в таком порядке, чтобы получилось правильное предложение. В качестве ответа запишите две последние буквы последнего слова:\nЕсть соль любовь жизни', 'type': 'text'},
    {'num': 17, 'text': 'Два рыбака поймали 36 рыб. Первый поймал в 8 раз больше, чем второй. Сколько поймал второй?', 'type': 'text'},
    {'num': 18, 'text': 'ВОСХОДИТЬ и ВОЗРОДИТЬ имеют:', 'options': ['сходное значение', 'противоположное', 'ни сходное, ни противоположное'], 'type': 'choice'},
    {'num': 19, 'text': 'Расставьте предлагаемые ниже слова в таком порядке, чтобы получилось утверждение. Если оно правильно, то ответом будет – П, если неправильно – Н.\nМхом обороты камень набирает заросший', 'type': 'text'},
    {'num': 20, 'text': 'Какие две из приведенных ниже фраз имеют одинаковый смысл:\n1) Держать нос по ветру\n2) Пустой мешок не стоит\n3) Трое докторов не лучше одного\n4) Не все то золото, что блестит\n5) У семи нянек дитя без глаза\n\n*Введите ответ в формате: X-Y (например: 1-3)*', 'type': 'text'},
    {'num': 21, 'text': 'Какое число должно стоять на месте знака «?»:\n\n73     66     59     52     45     38     ?', 'type': 'text'},
    {'num': 22, 'text': 'Длительность дня и ночи в сентябре почти такая же как и в:', 'options': ['июне', 'марте', 'мае', 'ноябре'], 'type': 'choice'},
    {'num': 23, 'text': 'Предположим, что первые два утверждения верны. Тогда заключительное будет:\n\nВсе передовые люди – члены демократической партии.\nВсе передовые люди занимают крупные посты.\nНекоторые члены демократической партии занимают крупные посты.', 'options': ['верно', 'неверно', 'неопределенно'], 'type': 'choice'},
    {'num': 24, 'text': 'Поезд проходит 75 см за ¼ сек. Если он будет ехать с той же скоростью, то какое расстояние он пройдет за 5 сек?', 'type': 'text'},
    {'num': 25, 'text': 'Если предположить, что два первых утверждения верны, то последнее:\n\nБоре столько же лет, сколько Маше\nМаша моложе Жени.\nБоря моложе Жени.', 'options': ['верно', 'неверно', 'неопределенно'], 'type': 'choice'},
    {'num': 26, 'text': 'Пять полукилограммовых пачек мясного фарша стоят 2 доллара. Сколько килограммов фарша можно купить за 80 центов?', 'type': 'text'},
    {'num': 27, 'text': 'РАССТИЛАТЬ, РАСТЯНУТЬ. Эти слова:', 'options': ['схожи по смыслу', 'противоположны', ' ни схожи, ни противоположны'], 'type': 'choice'},
    {'num': 28, 'text': 'Предположим, что два первых утверждения верны. Тогда последнее будет:\n\nСаша поздоровался с Машей.\nМаша поздоровалась с Дашей.\nСаша поздоровался с Дашей.', 'options': ['верно', 'неверно', 'неопределенно'], 'type': 'choice'},
    {'num': 29, 'text': 'Автомобиль «Лада» стоимостью $2400 был уценен во время сезонной распродажи на 33 1/3%. Сколько стоил автомобиль во время распродажи?', 'type': 'text'},
    {'num': 30, 'text': 'На платье 2 1/3 метра ткани. Сколько платьев можно сшить из 42 м ткани?', 'type': 'text'},
    {'num': 31, 'text': 'Значения следующих двух предложений:\n\nТрое докторов не лучше одного.\nЧем больше докторов, тем больше болезней.', 'options': ['подобны', 'противоположны', ' ни схожи, ни противоположны'], 'type': 'choice'},
    {'num': 32, 'text': 'УВЕЛИЧИВАТЬ. РАСШИРЯТЬ. Эти слова:', 'options': ['сходны', 'противоположны', 'ни сходны, ни противоположны'], 'type': 'choice'},
    {'num': 33, 'text': 'Смысл двух английских пословиц:\n\nШвартоваться лучше двумя якорями.\nНе клади все яйца в одну корзину.', 'options': ['схож', 'противоположен', 'ни схож, ни противоположен'], 'type': 'choice'},
    {'num': 34, 'text': 'Бакалейщик купил ящик с апельсинами за 3,6 доллара. В ящике их было 12 дюжин. Он знает, что 2 дюжины испортятся еще до того, как он продаст все апельсины. По какой цене ему нужно продать апельсины, чтобы получить прибыль в 1/3 закупочной цены?', 'type': 'text'},
    {'num': 35, 'text': 'ПРЕТЕНЗИЯ, ПРЕТЕНЗИОННЫЙ. Эти слова по своему значению:', 'options': ['сходны', 'противоположны', 'ни сходны, ни противоположны'], 'type': 'choice'},
    {'num': 36, 'text': 'Если полкило картошки стоило 0,0125 руб., то, сколько килограмм можно купить за 50 коп.?', 'type': 'text'},
    {'num': 37, 'text': 'Один из членов ряда не подходит к другим. Каким числом Вы бы его заменили?\n\n1/4     1/8     1/8     1/4     1/8     1/8     1/4     1/8     1/6', 'type': 'text'},
    {'num': 38, 'text': 'ОТРАЖАЕМЫЙ, ВООБРАЖАЕМЫЙ. Эти слова являются:', 'options': ['сходны', 'противоположны', ' ни сходны, ни противоположны'], 'type': 'choice'},
    {'num': 39, 'text': 'Сколько соток составляет участок 70 м на 20 м?', 'type': 'text'},
    {'num': 40, 'text': 'Следующие две фразы по значение:\n\nХорошие вечи дешевы, плохие дороги.\nХорошее качество обеспечивается простотой, плохое – сложностью.', 'options': ['сходны', 'противоположны', 'ни сходны, ни противоположны'], 'type': 'choice'},
    {'num': 41, 'text': 'Солдат, стреляя в цель, поразил ее в 12 ½ % случаев. Сколько раз должен выстрелить солдат, чтобы поразить ее сто раз?', 'type': 'text'},
    {'num': 42, 'text': 'Один из членов ряда не подходит к другим. Какое число Вы бы добавили на его место?\n\n1/4     1/6     1/8     1/9     1/12     1/14', 'type': 'text'},
    {'num': 43, 'text': 'Три партнера по акционерному обществу «Интенсивник» решили поделить прибыль поровну. Т. вложил в дело $4500, К. - $3500, П. - $2000. Если прибыль составляет $2400, то на сколько меньше прибыли получит Т. по сравнению с тем, как если бы прибыль была разделена пропорционально вкладам?', 'type': 'text'},
    {'num': 44, 'text': 'Какие из приведенных ниже пословиц имеют сходный смысл?\n1) Куй железо, пока горячо.\n2) Один в поле не воин.\n3) Лес рубят, щепки летят.\n4) Не все то золото, что блестит\n5) Не по виду суди, а по делам гляди.\n\n*Введите ответ в формате: X+Y (например: 1+3)*', 'type': 'text'},
    {'num': 45, 'text': 'Значение следующих фраз:\n\nЛес рубят, щепки летят.\nБольшое дело не бывает без потерь.', 'options': ['сходно', 'противоположно', 'ни сходно, ни противоположно'], 'type': 'choice'},
    {'num': 46, 'text': 'В печатающейся статье 24000 слов. Редактор решил использовать шрифт двух размеров. При использовании шрифта большего размера на странице умещается 900 слов, меньшего – 1200. Статья должна занять 21 полную страницу в журнале. Сколько страниц должно быть напечатано меньшим шрифтом?', 'type': 'text'},
]

correct_answers = [
    2,
    2,
    4,
    1,
    3,
    1,
    3,
    0,
    4,
    1,
    2,
    '270',
    1,
    2,
    4,
    'сть',
    '4',
    0,
    'Н',
    '3-5',
    '31',
    1,
    2,
    '15',
    0,
    '1',
    0,
    2,
    '1600',
    '18',
    0,
    0,
    0,
    '0.06',
    0,
    '20',
    '1/6',
    0,
    '14',
    0,
    '800',
    '1/10',
    '200',
    '1+3',
    0,
    '14'
]

assert len(questions) == 46 and len(correct_answers) == 46, f"Вопросы: {len(questions)}, Ответы: {len(correct_answers)}"

async def update_timer_in_message(user_id: int):
    logger.debug(f"Запуск таймера для пользователя {user_id}")
    while user_id in user_data and user_data[user_id].get('start_time'):
        data = user_data[user_id]
        start_time = data['start_time']
        message_id = data.get('current_question_message_id')
        chat_id = data['chat_id']

        if data.get('in_navigation_mode'):
            await asyncio.sleep(1)
            continue

        if not message_id:
            await asyncio.sleep(1)
            continue

        now = datetime.now()
        duration = timedelta(minutes=15)
        left = start_time + duration - now

        if left <= timedelta(seconds=0):
            logger.info(f"Время истекло для пользователя {user_id}")
            from aiogram.fsm.context import FSMContext
            from aiogram.fsm.storage.memory import MemoryStorage
            storage_temp = MemoryStorage()
            state_temp = FSMContext(storage=storage_temp, key='temp')
            await finish_test(bot, user_id, chat_id, state_temp)
            break

        seconds = int(left.total_seconds())
        minutes = seconds // 60
        secs = seconds % 60
        timer_text = f"⏰ *Оставшееся время:* `{minutes:02d}:{secs:02d}`"

        q_idx = await get_next_question_index(user_id)
        if q_idx is None:
            await asyncio.sleep(1)
            continue

        q = questions[q_idx]

        try:
            if q['type'] == 'text':
                kb = await create_text_question_keyboard(user_id, q_idx)
                await bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=message_id,
                    text=f"{timer_text}\n\n*Вопрос {q['num']}:*\n\n{q['text']}\n\n💬 *Введите ваш ответ текстом:*",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
                    parse_mode="Markdown"
                )
            else:
                kb = await create_choice_question_keyboard(user_id, q_idx, q, False)
                await bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=message_id,
                    text=f"{timer_text}\n\n*Вопрос {q['num']}:*\n\n{q['text']}",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
                    parse_mode="Markdown"
                )
        except Exception as e:
            logger.debug(f"Не удалось обновить сообщение для пользователя {user_id}: {e}")

        await asyncio.sleep(1)
    logger.debug(f"Таймер завершен для пользователя {user_id}")

@dp.message(Command("start"))
async def start_handler(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    username = message.from_user.username

    logger.info(f"Пользователь {user_id} (@{username}) написал /start")

    if user_id in ADMIN_USER_IDS:
        logger.info(f"Администратор {user_id} (@{username}) начал диалог")
        await message.answer(
            f"👋 Привет, администратор!\n\n"
            f"🆔 Ваш ID: {user_id}\n"
            f"📝 Username: @{username if username else 'нет'}\n\n"
            f"✅ Вы будете получать результаты тестов кандидатов.\n"
            f"📊 Результаты сохраняются в папке 'results/'\n"
            f"📝 Логи сохраняются в папке 'logs/'\n\n"
            f"Список администраторов: {ADMIN_USER_IDS}"
        )
        return

    logger.info(f"Кандидат {user_id} (@{username}) начал диалог")

    await state.clear()
    await message.answer(
        "Привет!\n"
        "Я – Василиса, бот-помощник HR-отдела группы компаний GLOBALPAS. "
        "Спасибо, что откликнулся на нашу вакансию!"
    )
    await message.answer("Давай с тобой познакомимся. Как тебя зовут?")
    await state.set_state(TestStates.waiting_name)

@dp.message(TestStates.waiting_name)
async def get_name(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    username = message.from_user.username

    if not message.text or not message.text.strip():
        logger.warning(f"Пользователь {user_id} не ввел имя")
        await message.answer("Пожалуйста, введите ваше имя.")
        return

    name = message.text.strip()
    logger.info(f"Пользователь {user_id} (@{username}) ввел имя: {name}")

    user_data[user_id] = {
        'name': name,
        'resume': None,
        'answers': {},
        'text_answers': {},
        'start_time': None,
        'pending': list(range(46)),
        'skipped': [],
        'answered_history': [],
        'question_history': [],
        'timer_message_id': None,
        'chat_id': message.chat.id,
        'current_question_message_id': None,
        'awaiting_text_answer_for': None,
        'last_skipped_question': None,
        'nav_page': 0,
        'in_navigation_mode': False,
        'last_visited_from_nav': None,
    }

    await message.answer(
        f"Очень приятно, {name}!\n"
        "Теперь прикрепи, пожалуйста, ссылку на свое резюме.\n\n"
        "✅ *Принимаются ссылки только из следующих источников:*\n"
        "• hh.ru (например: https://hh.ru/resume/1234567890abcdef)\n"
        "• Яндекс.Диск (disk.yandex.ru или yadi.sk)\n"
        "• Google Drive (drive.google.com)\n\n"
        "Пожалуйста, отправьте корректную ссылку на резюме.",
        parse_mode="Markdown"
    )
    await state.set_state(TestStates.waiting_resume)

@dp.message(TestStates.waiting_resume)
async def get_resume(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    name = user_data.get(user_id, {}).get('name', 'Неизвестно')
    text = message.text or message.caption or ""

    logger.info(f"Пользователь {user_id} ({name}) отправил резюме: {text[:100]}...")

    if not text:
        logger.warning(f"Пользователь {user_id} не отправил текст резюме")
        await message.answer(
            "❌ Вы не отправили ссылку. Пожалуйста, отправьте ссылку на резюме.\n\n"
            "✅ *Принимаются ссылки только из следующих источников:*\n"
            "• hh.ru\n• Яндекс.Диск\n• Google Drive"
        )
        return

    urls = re.findall(r'https?://[^\s<>"]+|www\.[^\s<>"]+', text)

    if urls:
        resume_link = urls[0]
        logger.debug(f"Найдена ссылка в тексте: {resume_link}")
    else:
        resume_link = text.strip()

    if is_valid_resume_link(resume_link):
        logger.info(f"Резюме пользователя {user_id} принято: {resume_link}")
        user_data[user_id]['resume'] = resume_link

        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="Начать тест", callback_data="start_test")]]
        )

        await message.answer(
            f"✅ Отлично, {user_data[user_id]['name']}! Ссылка на резюме принята.\n\n"
            "Теперь предлагаю пройти тебе небольшой тест на 15 минут.\n"
            "Постарайся ответить на столько вопросов, на сколько сможешь. "
            "Не волнуйся и не трать много времени на один вопрос.\n"
            "Если затрудняешься ответить – лучше перейти к следующему вопросу, "
            "ты всегда сможешь вернуться к нерешенным.\n\n"
            "Нажимай «Начать тест» – и в бой!",
            reply_markup=kb
        )
        await state.set_state(TestStates.test_active)
    else:
        logger.warning(f"Невалидное резюме от пользователя {user_id}: {resume_link}")
        await message.answer(
            "❌ *Это не корректная ссылка на резюме!*\n\n"
            "✅ *Пожалуйста, отправьте ссылку ТОЛЬКО из следующих источников:*\n"
            "• hh.ru (например: https://hh.ru/resume/...)\n"
            "• Яндекс.Диск (disk.yandex.ru или yadi.sk)\n"
            "• Google Drive (drive.google.com)\n\n"
            "❌ *Не принимаются:*\n"
            "• Файлы (документы, фото)\n"
            "• Ссылки на другие сайты\n"
            "• Простой текст без ссылки\n\n"
            "Примеры правильных ссылок:\n"
            "• https://hh.ru/resume/123abc456\n"
            "• https://disk.yandex.ru/d/abc123\n"
            "• https://drive.google.com/file/d/abc123\n\n"
            "Пожалуйста, отправьте правильную ссылку на резюме.",
            parse_mode="Markdown"
        )
        return

@dp.message(TestStates.waiting_resume, F.document | F.photo)
async def reject_files(message: types.Message):
    user_id = message.from_user.id
    logger.warning(f"Пользователь {user_id} отправил файл вместо ссылки на резюме")
    await message.answer(
        "❌ *Пожалуйста, отправьте именно ССЫЛКУ на резюме, а не файл.*\n\n"
        "✅ *Принимаются ссылки только из следующих источников:*\n"
        "• hh.ru\n• Яндекс.Диск\n• Google Drive\n\n"
        "Отправьте ссылку на ваше резюме в виде текстового сообщения.",
        parse_mode="Markdown"
    )

@dp.callback_query(F.data == "start_test")
async def start_test(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    name = user_data[user_id]['name']

    logger.info(f"Пользователь {user_id} ({name}) начал тест")

    user_data[user_id]['start_time'] = datetime.now()

    await callback.message.edit_reply_markup(reply_markup=None)

    if user_id in timer_tasks:
        logger.debug(f"Отменяем предыдущий таймер для пользователя {user_id}")
        timer_tasks[user_id].cancel()

    timer_tasks[user_id] = asyncio.create_task(update_timer_in_message(user_id))
    logger.debug(f"Запущен таймер для пользователя {user_id}")

    await callback.message.answer("✅ Тест начался! У вас 15 минут.")
    await show_next_question(callback.message, user_id, state)

async def get_next_question_index(user_id: int):
    if user_id not in user_data:
        return None

    data = user_data[user_id]
    answered = list(data['answers'].keys())
    text_answered = list(data['text_answers'].keys())
    all_answered = set(answered) | set(text_answered)

    if data.get('last_visited_from_nav') is not None:
        nav_q_idx = data['last_visited_from_nav']
        if nav_q_idx in all_answered:
            data['last_visited_from_nav'] = None
        else:
            return nav_q_idx

    for q_idx in data['pending']:
        if q_idx not in all_answered and q_idx not in data['skipped']:
            return q_idx

    if data['skipped']:
        for q_idx in data['skipped']:
            if q_idx not in all_answered:
                return q_idx

    return None

async def show_next_question(message: types.Message, user_id: int, state: FSMContext = None,
                             is_back_action: bool = False):
    if user_id not in user_data:
        return

    start_time = user_data[user_id]['start_time']
    now = datetime.now()
    if now - start_time > timedelta(minutes=15):
        logger.info(f"Время истекло для пользователя {user_id}")
        await finish_test(bot, user_id, message.chat.id, state)
        return

    q_idx = await get_next_question_index(user_id)

    if q_idx is None:
        logger.info(f"Все вопросы пройдены для пользователя {user_id}")
        await finish_test(bot, user_id, message.chat.id, state)
        return

    q = questions[q_idx]

    if not is_back_action and q_idx not in user_data[user_id]['question_history']:
        user_data[user_id]['question_history'].append(q_idx)

    if user_id in user_data and user_data[user_id].get('current_question_message_id'):
        try:
            await bot.delete_message(
                chat_id=user_data[user_id]['chat_id'],
                message_id=user_data[user_id]['current_question_message_id']
            )
        except Exception as e:
            logger.debug(f"Не удалось удалить сообщение для пользователя {user_id}: {e}")

    user_data[user_id]['in_navigation_mode'] = False

    start_time = user_data[user_id]['start_time']
    now = datetime.now()
    duration = timedelta(minutes=15)
    left = start_time + duration - now

    if left <= timedelta(seconds=0):
        await finish_test(bot, user_id, user_data[user_id]['chat_id'], state)
        return

    seconds = int(left.total_seconds())
    minutes = seconds // 60
    secs = seconds % 60
    timer_text = f"⏰ *Оставшееся время:* `{minutes:02d}:{secs:02d}`"

    if q['type'] == 'text':
        user_data[user_id]['awaiting_text_answer_for'] = q_idx
        kb = await create_text_question_keyboard(user_id, q_idx)

        instruction = await message.answer(
            f"{timer_text}\n\n"
            f"*Вопрос {q['num']}:*\n\n{q['text']}\n\n"
            "💬 *Введите ваш ответ текстом:*",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
            parse_mode="Markdown"
        )
        user_data[user_id]['current_question_message_id'] = instruction.message_id
        logger.debug(f"Показан текстовый вопрос {q['num']} для пользователя {user_id}")
        return

    kb = await create_choice_question_keyboard(user_id, q_idx, q, is_back_action)

    question_msg = await message.answer(
        f"{timer_text}\n\n"
        f"*Вопрос {q['num']}:*\n\n{q['text']}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
        parse_mode="Markdown"
    )

    user_data[user_id]['current_question_message_id'] = question_msg.message_id
    logger.debug(f"Показан вопрос с выбором {q['num']} для пользователя {user_id}")

async def create_text_question_keyboard(user_id: int, q_idx: int):
    kb = []

    kb.append([InlineKeyboardButton(text="⏭️ Пропустить этот вопрос", callback_data=f"skip_{q_idx}")])

    kb.append([InlineKeyboardButton(text="◀️ Назад к пропущенному вопросу", callback_data="go_back")])

    answered_count = len(user_data[user_id]['answers']) + len(user_data[user_id]['text_answers'])
    skipped_count = len(user_data[user_id]['skipped'])

    kb.append([InlineKeyboardButton(
        text=f"📊 Отвечено: {answered_count}/46, Пропущено: {skipped_count}",
        callback_data="progress_info"
    )])

    if user_data[user_id]['skipped']:
        kb.append([InlineKeyboardButton(text="📋 Показать пропущенные вопросы", callback_data="show_skipped")])

    kb.append([InlineKeyboardButton(text="🗺️ Навигация по всем вопросам", callback_data="show_all_questions")])

    kb.append([InlineKeyboardButton(text="🏁 Завершить тест", callback_data="finish_test")])

    return kb

async def create_choice_question_keyboard(user_id: int, q_idx: int, q: dict, is_back_action: bool = False):
    kb = []

    row_len = 1 if len(q['options']) <= 3 else 2
    row = []
    for i, opt in enumerate(q['options']):
        row.append(InlineKeyboardButton(text=f"{i + 1}. {opt}", callback_data=f"ans_{q_idx}_{i}"))
        if len(row) == row_len:
            kb.append(row)
            row = []
    if row:
        kb.append(row)

    kb.append([InlineKeyboardButton(text="⏭️ Пропустить этот вопрос", callback_data=f"skip_{q_idx}")])

    kb.append([InlineKeyboardButton(text="◀️ Назад к пропущенному вопросу", callback_data="go_back")])

    answered_count = len(user_data[user_id]['answers']) + len(user_data[user_id]['text_answers'])
    skipped_count = len(user_data[user_id]['skipped'])

    kb.append([InlineKeyboardButton(
        text=f"📊 Отвечено: {answered_count}/46, Пропущено: {skipped_count}",
        callback_data="progress_info"
    )])

    if user_data[user_id]['skipped']:
        kb.append([InlineKeyboardButton(text="📋 Показать пропущенные вопросы", callback_data="show_skipped")])

    kb.append([InlineKeyboardButton(text="🗺️ Навигация по всем вопросам", callback_data="show_all_questions")])

    kb.append([InlineKeyboardButton(text="🏁 Завершить тест", callback_data="finish_test")])

    return kb

@dp.callback_query(F.data.startswith("ans_"))
async def process_answer(callback: types.CallbackQuery, state: FSMContext):
    _, q_str, ans_str = callback.data.split("_")
    q_idx, ans_idx = int(q_str), int(ans_str)
    user_id = callback.from_user.id
    name = user_data.get(user_id, {}).get('name', 'Неизвестно')

    if user_id not in user_data:
        logger.warning(f"Попытка ответа от несуществующего пользователя {user_id}")
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    if q_idx not in user_data[user_id]['answered_history']:
        user_data[user_id]['answered_history'].append(q_idx)

    user_data[user_id]['answers'][q_idx] = ans_idx

    if q_idx in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].remove(q_idx)

    logger.info(f"Пользователь {user_id} ({name}) ответил на вопрос {questions[q_idx]['num']}: вариант {ans_idx}")

    await callback.answer("✅ Ответ сохранён!", show_alert=False)
    await show_next_question(callback.message, user_id, state)

@dp.message(TestStates.test_active, F.text)
async def process_text_answer(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    name = user_data.get(user_id, {}).get('name', 'Неизвестно')

    if user_id not in user_data:
        logger.warning(f"Попытка текстового ответа от несуществующего пользователя {user_id}")
        return

    if user_data[user_id].get('start_time') is None:
        logger.warning(f"Пользователь {user_id} отправил текст после завершения теста")
        await message.answer("Тест уже завершен. Начните новый тест с помощью /start")
        return

    q_idx = user_data[user_id].get('awaiting_text_answer_for')

    if q_idx is None:
        logger.warning(f"Пользователь {user_id} отправил текст без активного вопроса")
        if user_id in user_data and not user_data[user_id].get('start_time'):
            await message.answer("Тест уже завершен. Начните новый тест с помощью /start")
        return

    if q_idx not in user_data[user_id]['answered_history']:
        user_data[user_id]['answered_history'].append(q_idx)

    answer_text = message.text.strip()
    user_data[user_id]['text_answers'][q_idx] = answer_text

    if q_idx in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].remove(q_idx)

    user_data[user_id]['awaiting_text_answer_for'] = None

    logger.info(
        f"Пользователь {user_id} ({name}) ответил на текстовый вопрос {questions[q_idx]['num']}: {answer_text[:50]}...")

    await message.answer(f"✅ Ответ '{answer_text}' сохранён для вопроса {questions[q_idx]['num']}!")
    await show_next_question(message, user_id, state)

@dp.callback_query(F.data.startswith("skip_"))
async def process_skip(callback: types.CallbackQuery, state: FSMContext):
    q_idx = int(callback.data.split("_")[1])
    user_id = callback.from_user.id
    name = user_data.get(user_id, {}).get('name', 'Неизвестно')

    if user_id not in user_data:
        logger.warning(f"Попытка пропуска вопроса от несуществующего пользователя {user_id}")
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    answered = user_id in user_data and (
            q_idx in user_data[user_id]['answers'] or
            q_idx in user_data[user_id]['text_answers']
    )

    if not answered and q_idx not in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].append(q_idx)
        user_data[user_id]['last_skipped_question'] = q_idx
        logger.info(f"Пользователь {user_id} ({name}) пропустил вопрос {questions[q_idx]['num']}")

    await callback.answer("⏭️ Вопрос пропущен", show_alert=False)

    if user_data[user_id].get('awaiting_text_answer_for') == q_idx:
        user_data[user_id]['awaiting_text_answer_for'] = None

    await show_next_question(callback.message, user_id, state)

@dp.callback_query(F.data == "go_back")
async def go_back(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id

    if user_id not in user_data:
        logger.warning(f"Попытка возврата от несуществующего пользователя {user_id}")
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    if not user_data[user_id]['skipped']:
        await callback.answer("Нет пропущенных вопросов для возврата", show_alert=True)
        return

    last_skipped = None

    if user_data[user_id]['last_skipped_question'] is not None:
        last_skipped = user_data[user_id]['last_skipped_question']
    elif user_data[user_id]['skipped']:
        last_skipped = user_data[user_id]['skipped'][-1]

    if last_skipped is None:
        await callback.answer("Нет пропущенных вопросов", show_alert=True)
        return

    if last_skipped in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].remove(last_skipped)

    logger.info(f"Пользователь {user_id} возвращается к вопросу {questions[last_skipped]['num']}")

    await callback.answer(f"Возвращаемся к вопросу {questions[last_skipped]['num']}", show_alert=False)
    user_data[user_id]['awaiting_text_answer_for'] = None

    if last_skipped in user_data[user_id]['pending']:
        user_data[user_id]['pending'].remove(last_skipped)
    user_data[user_id]['pending'].insert(0, last_skipped)

    if user_data[user_id]['skipped']:
        user_data[user_id]['last_skipped_question'] = user_data[user_id]['skipped'][-1]
    else:
        user_data[user_id]['last_skipped_question'] = None

    await show_next_question(callback.message, user_id, state, is_back_action=True)

@dp.callback_query(F.data == "progress_info")
async def show_progress(callback: types.CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_data:
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    answered_count = len(user_data[user_id]['answers']) + len(user_data[user_id]['text_answers'])
    skipped_count = len(user_data[user_id]['skipped'])
    total_questions = 46
    remaining = total_questions - answered_count - skipped_count

    await callback.answer(
        f"📊 Прогресс:\n"
        f"Отвечено: {answered_count}/{total_questions}\n"
        f"Пропущено: {skipped_count}\n"
        f"Осталось: {remaining}",
        show_alert=True
    )

@dp.callback_query(F.data == "show_skipped")
async def show_skipped_questions(callback: types.CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_data or not user_data[user_id]['skipped']:
        await callback.answer("Нет пропущенных вопросов", show_alert=True)
        return

    skipped = user_data[user_id]['skipped']
    kb = []

    row = []
    for q_idx in skipped[:12]:
        q = questions[q_idx]
        row.append(InlineKeyboardButton(
            text=f"{q['num']}",
            callback_data=f"goto_{q_idx}"
        ))
        if len(row) == 3:
            kb.append(row)
            row = []

    if row:
        kb.append(row)

    if len(skipped) > 12:
        kb.append([InlineKeyboardButton(text="📄 Ещё пропущенные вопросы...", callback_data="show_more_skipped")])

    kb.append([InlineKeyboardButton(text="🔙 Назад к вопросу", callback_data="back_to_question")])

    await callback.message.edit_reply_markup(
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
    )
    await callback.answer()

@dp.callback_query(F.data == "show_all_questions")
async def show_all_questions(callback: types.CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_data:
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    user_data[user_id]['in_navigation_mode'] = True

    kb = []
    current_page = user_data[user_id].get('nav_page', 0)

    total_questions = 46
    questions_per_page = 10
    total_pages = (total_questions + questions_per_page - 1) // questions_per_page

    if current_page >= total_pages:
        current_page = total_pages - 1
    if current_page < 0:
        current_page = 0

    start_idx = current_page * questions_per_page
    end_idx = min(start_idx + questions_per_page, total_questions)

    for i in range(start_idx, end_idx):
        q_idx = i
        q = questions[q_idx]

        answered = q_idx in user_data[user_id]['answers'] or q_idx in user_data[user_id]['text_answers']
        skipped = q_idx in user_data[user_id]['skipped']

        if answered:
            status = "✅"
        elif skipped:
            status = "⏭️"
        else:
            status = "❓"

        kb.append([InlineKeyboardButton(
            text=f"{status} Вопрос {q['num']}",
            callback_data=f"goto_{q_idx}"
        )])

    nav_buttons = []
    if current_page > 0:
        nav_buttons.append(InlineKeyboardButton(text="◀️ Назад", callback_data="nav_prev"))

    nav_buttons.append(InlineKeyboardButton(text=f"Страница {current_page + 1}/{total_pages}", callback_data="noop"))

    if current_page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton(text="Вперёд ▶️", callback_data="nav_next"))

    if nav_buttons:
        kb.append(nav_buttons)

    kb.append([InlineKeyboardButton(text="🔙 Назад к вопросу", callback_data="back_to_question")])

    try:
        await callback.message.edit_reply_markup(
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
        )
        await callback.answer("Выберите вопрос для перехода", show_alert=False)
    except Exception as e:
        user_data[user_id]['in_navigation_mode'] = False
        logger.error(f"Ошибка при отображении навигации для пользователя {user_id}: {e}")
        await callback.answer("Ошибка при отображении навигации", show_alert=True)

@dp.callback_query(F.data == "nav_next")
async def nav_next(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if user_id in user_data:
        current_page = user_data[user_id].get('nav_page', 0)
        total_questions = 46
        questions_per_page = 10
        total_pages = (total_questions + questions_per_page - 1) // questions_per_page

        if current_page < total_pages - 1:
            user_data[user_id]['nav_page'] = current_page + 1
        await show_all_questions(callback)
    await callback.answer()

@dp.callback_query(F.data == "nav_prev")
async def nav_prev(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if user_id in user_data:
        current_page = user_data[user_id].get('nav_page', 0)
        if current_page > 0:
            user_data[user_id]['nav_page'] = current_page - 1
        await show_all_questions(callback)
    await callback.answer()

@dp.callback_query(F.data == "show_more_skipped")
async def show_more_skipped(callback: types.CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_data or not user_data[user_id]['skipped']:
        await callback.answer("Нет пропущенных вопросов", show_alert=True)
        return

    skipped = user_data[user_id]['skipped']
    kb = []

    row = []
    for q_idx in skipped:
        q = questions[q_idx]
        row.append(InlineKeyboardButton(
            text=f"{q['num']}",
            callback_data=f"goto_{q_idx}"
        ))
        if len(row) == 3:
            kb.append(row)
            row = []

    if row:
        kb.append(row)

    kb.append([InlineKeyboardButton(text="🔙 Назад к вопросу", callback_data="back_to_question")])

    await callback.message.edit_reply_markup(
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
    )
    await callback.answer()

@dp.callback_query(F.data == "noop")
async def noop(callback: types.CallbackQuery):
    await callback.answer()

@dp.callback_query(F.data.startswith("goto_"))
async def goto_question(callback: types.CallbackQuery, state: FSMContext):
    q_idx = int(callback.data.split("_")[1])
    user_id = callback.from_user.id
    name = user_data.get(user_id, {}).get('name', 'Неизвестно')

    if user_id not in user_data:
        logger.warning(f"Попытка перехода к вопросу от несуществующего пользователя {user_id}")
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    user_data[user_id]['last_visited_from_nav'] = q_idx

    if q_idx in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].remove(q_idx)
        if user_data[user_id]['skipped']:
            user_data[user_id]['last_skipped_question'] = user_data[user_id]['skipped'][-1]
        else:
            user_data[user_id]['last_skipped_question'] = None

    user_data[user_id]['awaiting_text_answer_for'] = None

    logger.info(f"Пользователь {user_id} ({name}) перешел к вопросу {questions[q_idx]['num']} из навигации")

    await callback.answer(f"Переходим к вопросу {questions[q_idx]['num']}", show_alert=False)

    if q_idx in user_data[user_id]['pending']:
        user_data[user_id]['pending'].remove(q_idx)
    user_data[user_id]['pending'].insert(0, q_idx)

    await show_next_question(callback.message, user_id, state)

@dp.callback_query(F.data == "back_to_question")
async def back_to_question(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id

    if user_id in user_data:
        user_data[user_id]['in_navigation_mode'] = False

    await show_next_question(callback.message, user_id, state)
    await callback.answer()

@dp.callback_query(F.data == "finish_test")
async def finish_test_cb(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    name = user_data.get(user_id, {}).get('name', 'Неизвестно')

    logger.info(f"Пользователь {user_id} ({name}) досрочно завершил тест")
    await callback.answer("Завершение теста...", show_alert=True)

    await state.clear()

    await finish_test(bot, user_id, callback.message.chat.id, state)

async def finish_test(bot: Bot, user_id: int, chat_id: int, state: FSMContext = None):
    if user_id not in user_data:
        logger.warning(f"Попытка завершения теста несуществующим пользователем {user_id}")
        return

    logger.info(f"Завершение теста для пользователя {user_id}")

    if user_id in timer_tasks:
        timer_tasks[user_id].cancel()
        del timer_tasks[user_id]
        logger.debug(f"Таймер отменен для пользователя {user_id}")

    choice_answers = user_data[user_id]['answers']
    text_answers = user_data[user_id]['text_answers']

    score = 0
    total_questions = 46
    answered_questions = []
    skipped_questions = []

    all_user_answers = []

    for q_idx in range(total_questions):
        q_num = q_idx + 1
        question = questions[q_idx]

        if q_idx in choice_answers:
            q_type = 'choice'
            user_answer_idx = choice_answers[q_idx]
            user_answer_text = question['options'][user_answer_idx] if user_answer_idx < len(
                question['options']) else f"Вариант {user_answer_idx + 1}"

        elif q_idx in text_answers:
            q_type = 'text'
            user_answer_text = text_answers[q_idx]

        else:
            q_type = 'skipped'
            user_answer_text = "НЕ ОТВЕЧЕНО"

        answer_detail = {
            'question_number': q_num,
            'question_type': q_type,
            'question_text': question['text'],
            'user_answer': user_answer_text,
            'options': question.get('options', []) if 'options' in question else []
        }

        all_user_answers.append(answer_detail)

        if q_type == 'skipped':
            skipped_questions.append(q_num)
        else:
            score += 1
            answered_questions.append(q_num)

    name = user_data[user_id]['name']
    resume = user_data[user_id]['resume']
    start_time = user_data[user_id]['start_time']
    end_time = datetime.now()
    duration = end_time - start_time
    minutes = int(duration.total_seconds() // 60)
    seconds = int(duration.total_seconds() % 60)
    time_spent = f"{minutes:02d}:{seconds:02d}"

    result_data = {
        'user_id': user_id,
        'name': name,
        'resume': resume,
        'test_date': end_time.strftime('%Y-%m-%d %H:%M:%S'),
        'test_duration': time_spent,
        'score': score,
        'total_questions': total_questions,
        'percentage': round(score / total_questions * 100, 1),
        'answered_questions': answered_questions,
        'skipped_questions': skipped_questions,
        'all_answers': all_user_answers,
        'choice_answers': choice_answers,
        'text_answers': text_answers
    }

    saved_file = save_user_result_to_file(user_id, result_data)

    if saved_file:
        logger.info(f"Результат пользователя {user_id} ({name}) сохранен в файл: {saved_file}")
    else:
        logger.error(f"Не удалось сохранить результат пользователя {user_id} в файл")

    result_text = (
        "🏆 *Супер! Поздравляем тебя с прохождением теста!*\n"
        "В скором времени наш менеджер свяжется с тобой.\n"
        f"До скорой встречи, {name}!"
    )

    try:
        if user_data[user_id].get('current_question_message_id'):
            try:
                await bot.delete_message(
                    chat_id=chat_id,
                    message_id=user_data[user_id]['current_question_message_id']
                )
                logger.debug(f"Сообщение с вопросом удалено для пользователя {user_id}")
            except Exception as e:
                logger.debug(f"Не удалось удалить сообщение для пользователя {user_id}: {e}")

        await bot.send_message(chat_id, result_text, parse_mode="Markdown")
        logger.info(f"Результат отправлен пользователю {user_id} ({name})")

        if ADMIN_USER_IDS:
            for admin_id in ADMIN_USER_IDS:
                try:
                    admin_header = (
                        "📊 *НОВЫЙ РЕЗУЛЬТАТ ТЕСТА*\n\n"
                        f"👤 *Имя кандидата:* {name}\n"
                        f"🆔 *ID пользователя:* {user_id}\n"
                        f"🔗 *Ссылка на резюме:* {resume}\n\n"
                        f"🎯 *Результат теста:* {score}/{total_questions} ({round(score / total_questions * 100, 1)}%)\n"
                        f"✅ *Отвечено вопросов:* {len(answered_questions)}\n"
                        f"⏭️ *Пропущено вопросов:* {len(skipped_questions)}\n"
                        f"⏱️ *Время прохождения:* {time_spent}\n\n"
                        f"📅 *Дата прохождения:* {end_time.strftime('%d.%m.%Y %H:%M')}\n"
                        f"────────────────────\n\n"
                        "📋 *ОТВЕТЫ КАНДИДАТА ПО ВОПРОСАМ:*"
                    )

                    await bot.send_message(
                        chat_id=int(admin_id),
                        text=admin_header,
                        parse_mode="Markdown"
                    )

                    for answer in all_user_answers:
                        q_num = answer['question_number']
                        q_type = answer['question_type']
                        q_text = answer['question_text']
                        user_answer = answer['user_answer']

                        question_msg = f"*Вопрос {q_num}*\n"

                        if q_type == 'choice':
                            question_msg += "📝 *Тип:* Выбор варианта\n"
                        elif q_type == 'text':
                            question_msg += "✍️ *Тип:* Текстовый ответ\n"
                        else:
                            question_msg += "⏭️ *Тип:* Пропущен\n"

                        question_msg += f"\n*Текст вопроса:*\n{q_text}\n"

                        if q_type == 'choice' and answer['options']:
                            question_msg += "\n*Варианты ответов:*\n"
                            for i, option in enumerate(answer['options']):
                                question_msg += f"{i + 1}. {option}\n"

                        question_msg += f"\n*Ответ кандидата:*\n"
                        if q_type == 'skipped':
                            question_msg += "❌ *ПРОПУЩЕНО*\n"
                        else:
                            if q_type == 'choice':
                                question_msg += f"📌 *Выбрал вариант:* {user_answer}\n"
                            else:
                                question_msg += f"📝 *Ввел текст:* {user_answer}\n"

                        question_msg += "\n" + "─" * 40 + "\n"

                        await bot.send_message(
                            chat_id=int(admin_id),
                            text=question_msg,
                            parse_mode="Markdown"
                        )

                        await asyncio.sleep(0.2)

                    summary_text = (
                        f"📈 *ИТОГОВАЯ СТАТИСТИКА*\n\n"
                        f"👤 *Кандидат:* {name}\n"
                        f"🎯 *Всего отвечено:* {score}/{total_questions}\n"
                        f"📊 *Процент отвеченных:* {round(score / total_questions * 100, 1)}%\n"
                        f"✅ *Отвечено:* {len(answered_questions)} шт.\n"
                        f"⏭️ *Пропущено:* {len(skipped_questions)} шт.\n\n"
                    )

                    if answered_questions:
                        summary_text += f"📌 *Номера отвеченных вопросов:*\n{', '.join(map(str, sorted(answered_questions)))}\n\n"

                    if skipped_questions:
                        summary_text += f"📌 *Номера пропущенных вопросов:*\n{', '.join(map(str, sorted(skipped_questions)))}\n\n"

                    summary_text += f"⏱️ *Общее время:* {time_spent}"

                    await bot.send_message(
                        chat_id=int(admin_id),
                        text=summary_text,
                        parse_mode="Markdown"
                    )

                    logger.info(f"Полные результаты отправлены администратору {admin_id} для пользователя {user_id}")

                except Exception as e:
                    logger.error(f"Не удалось отправить результат администратору {admin_id}: {e}")
        else:
            logger.warning("Список администраторов пуст, результаты никому не отправлены")

    except Exception as e:
        logger.error(f"Ошибка отправки результатов пользователю {user_id}: {e}")

    logger.info(f"ИТОГ ТЕСТА для пользователя {user_id} ({name}): "
                f"{score}/{total_questions} ({round(score / total_questions * 100, 1)}%), "
                f"время: {time_spent}, "
                f"отвечено: {len(answered_questions)}, "
                f"пропущено: {len(skipped_questions)}")

    if user_id in user_data:
        del user_data[user_id]
        logger.debug(f"Данные пользователя {user_id} удалены из памяти")

    if state:
        await state.clear()

async def main():
    logger.info("=" * 50)
    logger.info("Бот запущен")
    logger.info(f"Токен бота: {TOKEN[:10]}...")
    logger.info(f"Результаты будут отправляться администратору: {ADMIN_USER_IDS}")
    logger.info(f"Логи сохраняются в папку: {LOG_DIR}")
    logger.info(f"Результаты сохраняются в папку: {RESULTS_DIR}")
    logger.info("=" * 50)

    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка при запуске бота: {e}")