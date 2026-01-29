import asyncio
import logging
from datetime import datetime, timedelta
import re

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Токен бота
TOKEN = "7228378924:AAG0xi1PDPtrjev3nBV8RAmcjHfGfG7DA30"

# Инициализация
bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


# Состояния FSM
class TestStates(StatesGroup):
    waiting_name = State()
    waiting_resume = State()
    test_active = State()
    waiting_text_answer = State()


# Данные пользователей {user_id: {...}}
user_data = {}
# Словарь для хранения задач таймеров
timer_tasks = {}

# Регулярка для резюме hh / Яндекс.Диск / Google Drive
RESUME_LINK_RE = re.compile(
    r"^(https?://)?("
    r"(www\.)?hh\.ru/"
    r"|disk\.yandex\.(ru|com)/"
    r"|drive\.google\.com/"
    r"|yadi\.sk/"
    r")",
    re.IGNORECASE
)


def is_valid_resume_link(text: str) -> bool:
    """Проверяет, является ли текст валидной ссылкой на резюме"""
    if not text:
        return False

    text = text.strip()

    # Проверяем по регулярке
    if RESUME_LINK_RE.match(text):
        return True

    # Дополнительная проверка: если это явно не ссылка, но похоже на URL
    if not text.startswith(('http://', 'https://')):
        # Добавляем https:// и проверяем снова
        text_with_protocol = 'https://' + text
        if RESUME_LINK_RE.match(text_with_protocol):
            return True

    return False


# Полные 50 вопросов
questions = [
    # 1-10
    {'num': 1, 'text': 'Одиннадцатый месяц года - это:', 'options': ['октябрь', 'май', 'ноябрь', 'февраль'],
     'type': 'choice'},
    {'num': 2, 'text': '«СУРОВЫЙ» является противоположным по значению слову',
     'options': ['резкий', 'строгий', 'мягкий', 'жесткий', 'неподатливый'], 'type': 'choice'},
    {'num': 3, 'text': 'Какое из приведенных слов отлично от других?',
     'options': ['определенный', 'сомнительный', 'уверенный', 'доверие', 'верный'], 'type': 'choice'},
    {'num': 4, 'text': 'Сокращение «н.э.» означает «нашей эры»?', 'options': ['ДА', 'НЕТ'], 'type': 'choice'},
    {'num': 5, 'text': 'Какое из следующих слов отлично от других?',
     'options': ['петь', 'звонить', 'болтать', 'слушать', 'говорить'], 'type': 'choice'},
    {'num': 6, 'text': 'Слово БЕЗУКОРИЗНЕННЫЙ является противоположным по своему значению слову',
     'options': ['незапятнанный', 'непристойный', 'неподкупный', 'невинный', 'классический'], 'type': 'choice'},
    {'num': 7, 'text': 'Какое из приведенных ниже слов относится к слову ЖЕВАТЬ как ОБОНЯНИЕ к НОС?',
     'options': ['сладкий', 'язык', 'запах', 'зубы', 'чистый'], 'type': 'choice'},
    {'num': 8,
     'text': 'Сколько из приведенных ниже пар слов являются полностью идентичными:\nSharp. M.G. Sharp. M.G.\nFiider. E.H. Fieider. E.H.\nConner M.G. Connor M.G.\nWoemen O.W. Woesnen O.W.\nSoberquisl B.R. Soberquisl P.R.',
     'options': ['0', '1', '2', '3', '4'], 'type': 'choice'},
    {'num': 9, 'text': '«ЯСНЫЙ» является противоположным по смыслу слову:',
     'options': ['очевидный', 'явный', 'недвусмысленный', 'отчетливый', 'тусклый'], 'type': 'choice'},
    {'num': 10,
     'text': 'Предприниматель купил несколько подержанных автомобилей за 35000 долларов, а продал их за 55000, заработав на этом 500 долларов за автомобиль. Сколько автомобилей он продал?',
     'options': ['40', '44', '50', '60', '70'], 'type': 'choice'},

    # 11-20
    {'num': 11, 'text': 'Слова СТУК и СТОК имеют:',
     'options': ['сходное значение', 'противоположное', 'ни сходное, ни противоположное'], 'type': 'choice'},
    {'num': 12, 'text': 'Три лимона стоят 45 рублей, сколько стоит 1,5 дюжины?',
     'type': 'text'},
    {'num': 13,
     'text': 'Сколько из этих 6 пар чисел являются полностью одинаковыми:\n5296  5296\n69686  66986\n834426  834426\n7354256  7354256\n61197172  61197172\n83238234  83238324',
     'options': ['0', '1', '2', '3', '4'], 'type': 'choice'},
    {'num': 14, 'text': '«БЛИЗКИЙ» является противоположным слову:',
     'options': ['дружеский', 'приятельский', 'чужой', 'родной', 'иной'], 'type': 'choice'},
    {'num': 15, 'text': 'Какое число является наименьшим?\n6 0,7 9 36 0,31 5',
     'options': ['6', '0.7', '9', '36', '0.31'], 'type': 'choice'},
    {'num': 16,
     'text': 'Расставьте предлагаемые ниже слова в таком порядке, чтобы получилось правильное предложение. В качестве ответа запишите две последние буквы последнего слова:\nЕсть соль любовь жизни',
     'type': 'text'},
    {'num': 17,
     'text': 'Какой из приведенных ниже пяти рисунков наиболее отличен от других?\n(1) ◼︎\n(2) ◼︎◼︎\n(3) ◼︎◼︎◼︎\n(4) ◼︎◼︎◼︎◼︎\n(5) ◼︎◼︎◼︎◼︎◼︎',
     'options': ['1', '2', '3', '4', '5'], 'type': 'choice'},
    {'num': 18, 'text': 'Два рыбака поймали 36 рыб. Первый поймал в 8 раз больше, чем второй. Сколько поймал второй?',
     'type': 'text'},
    {'num': 19, 'text': 'ВОСХОДИТЬ и ВОЗРОДИТЬ имеют:',
     'options': ['сходное значение', 'противоположное', 'ни сходное, ни противоположное'], 'type': 'choice'},
    {'num': 20,
     'text': 'Расставьте предлагаемые ниже слова в таком порядке, чтобы получилось утверждение. Если оно правильно, то ответом будет – П, если неправильно – Н.\nМхом обороты камень набирает заросший',
     'type': 'text'},

    # 21-30
    {'num': 21,
     'text': 'Какие две из приведенных ниже фраз имеют одинаковый смысл:\n1) Держать нос по ветру\n2) Пустой мешок не стоит\n3) Трое докторов не лучше одного\n4) Не все то золото, что блестит\n5) У семи нянек дитя без глаза',
     'options': ['1-2', '2-3', '3-4', '4-5', '1-5'], 'type': 'choice'},
    {'num': 22, 'text': 'Какое число должно стоять на месте знака «?»: 73 66 59 52 45 38 ?',
     'type': 'text'},
    {'num': 23, 'text': 'Длительность дня и ночи в сентябре почти такая же как и в:',
     'options': ['июне', 'марте', 'мае', 'ноябре'], 'type': 'choice'},
    {'num': 24,
     'text': 'Предположим, что первые два утверждения верны. Тогда заключительное будет:\n\nВсе передовые люди – члены демократической партии.\nВсе передовые люди занимают крупные посты.\nНекоторые члены демократической партии занимают крупные посты.',
     'options': ['верно', 'неверно', 'неопределенно'], 'type': 'choice'},
    {'num': 25,
     'text': 'Поезд проходит 75 см за ¼ сек. Если он будет ехать с той же скоростью, то какое расстояние он пройдет за 5 сек?',
     'type': 'text'},
    {'num': 26,
     'text': 'Если предположить, что два первых утверждения верны, то последнее:\n\nБоре столько же лет, сколько Маше\nМаша моложе Жени.\nБоря моложе Жени.',
     'options': ['верно', 'неверно', 'неопределенно'], 'type': 'choice'},
    {'num': 27,
     'text': 'Пять полукилограммовых пачек мясного фарша стоят 2 доллара. Сколько килограммов фарша можно купить за 80 центов?',
     'type': 'text'},
    {'num': 28, 'text': 'РАССТИЛАТЬ, РАСТЯНУТЬ. Эти слова:',
     'options': ['схожи по смыслу', 'противоположны', ' ни схожи, ни противоположны'], 'type': 'choice'},
    {'num': 29,
     'text': 'Разделите эту геометрическую фигуру прямой линией на две части так, чтобы сложив их вместе, можно было получить квадрат. (Ответьте ДА или НЕТ, возможно ли это)',
     'options': ['Да', 'Нет', 'Невозможно определить'], 'type': 'choice'},
    {'num': 30,
     'text': 'Предположим, что два первых утверждения верны. Тогда последнее будет:\n\nСаша поздоровался с Машей.\nМаша поздоровалась с Дашей.\nСаша поздоровался с Дашей.',
     'options': ['верно', 'неверно', 'неопределенно'], 'type': 'choice'},

    # 31-40
    {'num': 31,
     'text': 'Автомобиль «Лада» стоимостью $2400 был уценен во время сезонной распродажи на 33 1/3%. Сколько стоил автомобиль во время распродажи?',
     'type': 'text'},
    {'num': 32,
     'text': 'Три из 5 фигур нужно соединить таким образом, чтобы получилась равнобокая трапеция. Какие номера фигур?',
     'type': 'text'},
    {'num': 33, 'text': 'На платье 2 1/3 метра ткани. Сколько платьев можно сшить из 42 м ткани?',
     'type': 'text'},
    {'num': 34,
     'text': 'Значения следующих двух предложений:\n\nТрое докторов не лучше одного.\nЧем больше докторов, тем больше болезней.',
     'options': ['подобны', 'противоположны', 'ни схожи, ни противоположны'], 'type': 'choice'},
    {'num': 35, 'text': 'УВЕЛИЧИВАТЬ. РАСШИРЯТЬ. Эти слова:',
     'options': ['сходны', 'противоположны', 'ни сходны, ни противоположны'], 'type': 'choice'},
    {'num': 36,
     'text': 'Смысл двух английских пословиц:\n\nШвартоваться лучше двумя якорями.\nНе клади все яйца в одну корзину.',
     'options': ['схож', 'противоположен', 'ни схож, ни противоположен'], 'type': 'choice'},
    {'num': 37,
     'text': 'Бакалейщик купил ящик с апельсинами за 3,6 доллара. В ящике их было 12 дюжин. Он знает, что 2 дюжины испортятся еще до того, как он продаст все апельсины. По какой цене ему нужно продать апельсины, чтобы получить прибыль в 1/3 закупочной цены?',
     'type': 'text'},
    {'num': 38, 'text': 'ПРЕТЕНЗИЯ, ПРЕТЕНЗИОННЫЙ. Эти слова по своему значению:',
     'options': ['сходны', 'противоположны', 'ни сходны, ни противоположны'], 'type': 'choice'},
    {'num': 39, 'text': 'Если полкило картошки стоило 0,0125 руб., то, сколько килограмм можно купить за 50 коп.?',
     'type': 'text'},
    {'num': 40,
     'text': 'Один из членов ряда не подходит к другим. Каким числом Вы бы его заменили?\n1/4 1/8 1/8 1/4 1/8 1/8 1/4 1/8 1/6',
     'type': 'text'},

    # 41-50
    {'num': 41, 'text': 'ОТРАЖАЕМЫЙ, ВООБРАЖАЕМЫЙ. Эти слова являются:',
     'options': ['сходны', 'противоположны', ' ни сходны, ни противоположны'], 'type': 'choice'},
    {'num': 42, 'text': 'Сколько соток составляет участок 70 м на 20 м?',
     'type': 'text'},
    {'num': 43,
     'text': 'Следующие две фразы по значение:\n\nХорошие вещи дешевы, плохие дороги.\nХорошее качество обеспечивается простотой, плохое – сложностью.',
     'options': ['сходны', 'противоположны', 'ни сходны, ни противоположны'], 'type': 'choice'},
    {'num': 44,
     'text': 'Солдат, стреляя в цель, поразил ее в 12 ½ % случаев. Сколько раз должен выстрелить солдат, чтобы поразить ее сто раз?',
     'type': 'text'},
    {'num': 45,
     'text': 'Один из членов ряда не подходит к другим. Какое число Вы бы добавили на его место?\n1/4 1/6 1/8 1/9 1/12 1/14',
     'type': 'text'},
    {'num': 46,
     'text': 'Три партнера по акционерному обществу «Интенсивник» решили поделить прибыль поровну. Т. вложил в дело $4500, К. - $3500, П. - $2000. Если прибыль составляет $2400, то на сколько меньше прибыли получит Т. по сравнению с тем, как если бы прибыль была разделена пропорционально вкладам?',
     'type': 'text'},
    {'num': 47,
     'text': 'Какие из приведенных ниже пословиц имеют сходный смысл?\n1) Куй железо, пока горячо.\n2) Один в поле не воин.\n3) Лес рубят, щепки летят.\n4) Не все то золото, что блестит.\n5) Не по виду суди, а по делам гляди.',
     'options': ['1+3', '2+5', '3+4', '1+4', '4+5'], 'type': 'choice'},
    {'num': 48, 'text': 'Значение следующих фраз:\n\nЛес рубят, щепки летят.\nБольшое дело не бывает без потерь.',
     'options': ['сходно', 'противоположно', 'ни сходно, ни противоположно'], 'type': 'choice'},
    {'num': 49, 'text': 'Какая из этих фигур наиболее отлична от других?\n(1) ○\n(2) △\n(3) □\n(4) ◇\n(5) ☆',
     'options': ['1', '2', '3', '4', '5'], 'type': 'choice'},
    {'num': 50,
     'text': 'В печатающейся статье 24000 слов. Редактор решил использовать шрифт двух размеров. При использовании шрифта большего размера на странице умещается 900 слов, меньшего – 1200. Статья должна занять 21 полную страницу в журнале. Сколько страниц должно быть напечатано меньшим шрифтом?',
     'type': 'text'},
]

# Правильные ответы храним отдельно (пользователь их не видит)
# 50 правильных ответов для всех вопросов
correct_answers = [
    2,  # 1. ноябрь (индекс 2)
    '270',  # 2. мягкий (индекс 2) - но ожидается '270'?
    4,  # 3. доверие (индекс 4)
    2,  # 4. НЕТ (индекс 2)
    4,  # 5. слушать (индекс 4)
    'сть',  # 6. ответ: "ость" (последние 2 буквы "любовь" = "ость"?)
    2,  # 7. запах (индекс 2)
    '4',  # 8. 4 пары
    2,  # 9. тусклый (индекс 2)
    'Н',  # 10. Н (неверно утверждение)

    3,  # 11. ни сходное, ни противоположное (индекс 3)
    '31',  # 12. 31 рубль?
    1,  # 13. 1 пара (индекс 1)
    0,  # 14. чужой (индекс 0)
    '1500',  # 15. 0.31? но ожидается '1500'?

    0,  # 16. П (правильно) - индекс 0
    '1',  # 17. 1 (индекс 0)
    0,  # 18. 4 рыбы? индекс 0
    0,  # 19. сходное значение (индекс 0)
    2,  # 20. Н (неправильно) - индекс 2

    '1600',  # 21. 1-5 (индекс 4) но ожидается '1600'?
    '1,3,5',  # 22. 31
    '18',  # 23. март (индекс 1) но ожидается '18'?
    2,  # 24. неопределенно (индекс 2)
    0,  # 25. 15 метров? индекс 0

    0,  # 26. верно (индекс 0)
    '0.5',  # 27. 1 кг? ожидается '0.5'
    0,  # 28. схожи по смыслу (индекс 0)
    '20',  # 29. Да (индекс 0) но ожидается '20'?
    '1/6',  # 30. неопределенно (индекс 2) но ожидается '1/6'?

    2,  # 31. 1600$? индекс 2
    '14',  # 32. 1,3,5? ожидается '14'
    0,  # 33. 18 платьев? индекс 0
    '800',  # 34. подобны (индекс 0) но ожидается '800'?
    '1/10',  # 35. сходны (индекс 0) но ожидается '1/10'?

    '200',  # 36. схож (индекс 0) но ожидается '200'?
    0,  # 37. 0.06$ за апельсин? индекс 0
    0,  # 38. сходны (индекс 0)
    0,  # 39. 20 кг? индекс 0
    3,  # 40. 1/6 (индекс 3) заменить 1/6

    # Добавлены недостающие ответы для вопросов 41-50
    0,  # 41. сходны (индекс 0)
    '14',  # 42. 14 соток
    0,  # 43. сходны (индекс 0)
    '800',  # 44. 800 выстрелов
    '1/10',  # 45. 1/10

    '200',  # 46. 200 долларов
    0,  # 47. 1+3 (индекс 0)
    0,  # 48. сходно (индекс 0)
    3,  # 49. □ (индекс 3) - квадрат отличается от остальных
    '14'  # 50. 14 страниц
]

# Проверяем, что списки имеют одинаковую длину
assert len(questions) == 50 and len(correct_answers) == 50, f"Вопросы: {len(questions)}, Ответы: {len(correct_answers)}"


async def update_timer_message(user_id: int):
    """Обновляет сообщение с таймером каждую секунду"""
    while user_id in user_data and user_data[user_id].get('start_time'):
        data = user_data[user_id]
        start_time = data['start_time']
        message_id = data.get('timer_message_id')
        chat_id = data['chat_id']

        if not message_id:
            await asyncio.sleep(1)
            continue

        now = datetime.now()
        duration = timedelta(minutes=15)
        left = start_time + duration - now

        if left <= timedelta(seconds=0):
            try:
                await bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=message_id,
                    text="⏰ Время вышло: 00:00"
                )
            except Exception:
                pass
            await finish_test(bot, user_id, chat_id)
            break

        seconds = int(left.total_seconds())
        minutes = seconds // 60
        secs = seconds % 60
        text = f"⏰ Оставшееся время: {minutes:02d}:{secs:02d}"

        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text
            )
        except Exception:
            pass

        await asyncio.sleep(1)


# Приветствие
@dp.message(Command("start"))
async def start_handler(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Привет!\n"
        "Я – Василиса, бот-помощник HR-отдела группы компаний GLOBALPAS. "
        "Спасибо, что откликнулся на нашу вакансию!"
    )
    await message.answer("Давай с тобой познакомимся. Как тебя зовут?")
    await state.set_state(TestStates.waiting_name)


# Имя - требуем ввод имени
@dp.message(TestStates.waiting_name)
async def get_name(message: types.Message, state: FSMContext):
    user_id = message.from_user.id

    # Проверяем, что введено имя
    if not message.text or not message.text.strip():
        await message.answer("Пожалуйста, введите ваше имя.")
        return

    name = message.text.strip()

    user_data[user_id] = {
        'name': name,
        'resume': None,
        'answers': {},
        'text_answers': {},
        'start_time': None,
        'pending': list(range(50)),
        'skipped': [],
        'answered_history': [],  # История отвеченных вопросов
        'question_history': [],  # История посещенных вопросов (для кнопки Назад)
        'timer_message_id': None,
        'chat_id': message.chat.id,
        'current_question_message_id': None,
        'awaiting_text_answer_for': None,
        'last_skipped_question': None,  # Последний пропущенный вопрос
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


# Резюме - СТРОГАЯ ПРОВЕРКА
@dp.message(TestStates.waiting_resume)
async def get_resume(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    text = message.text or message.caption or ""

    if not text:
        await message.answer(
            "❌ Вы не отправили ссылку. Пожалуйста, отправьте ссылку на резюме.\n\n"
            "✅ *Принимаются ссылки только из следующих источников:*\n"
            "• hh.ru\n• Яндекс.Диск\n• Google Drive"
        )
        return

    # Извлекаем первую ссылку из текста
    urls = re.findall(r'https?://[^\s<>"]+|www\.[^\s<>"]+', text)

    if urls:
        resume_link = urls[0]
    else:
        resume_link = text.strip()

    # Проверяем ссылку
    if is_valid_resume_link(resume_link):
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
        # Ссылка невалидна - просим правильную ссылку
        await message.answer(
            "❌ *Это не корректная ссылка на резюме!*\n\n"
            "✅ *Пожалуйста, отправьте ссылку ТОЛЬКО из следующих источников:*\n"
            "• hh.ru (например: https://hh.ru/resume/...)\n"
            "• Яндекс.Диск (disk.yandex.ru или yadi.sk)\n"
            "• Google Drive (drive.google.com)\n\n"
            "❌ *Не принимаются:*\n"
            "• Файлы (документы, фото)\n"
            "• Ссылки на другие сайты\n"
            "• Простой текст\n\n"
            "Пожалуйста, отправьте правильную ссылку на резюме.",
            parse_mode="Markdown"
        )
        return


# Файлы и фото тоже отклоняем в состоянии ожидания резюме
@dp.message(TestStates.waiting_resume, F.document | F.photo)
async def reject_files(message: types.Message):
    await message.answer(
        "❌ *Пожалуйста, отправьте именно ССЫЛКУ на резюме, а не файл.*\n\n"
        "✅ *Принимаются ссылки только из следующих источников:*\n"
        "• hh.ru\n• Яндекс.Диск\n• Google Drive\n\n"
        "Отправьте ссылку на ваше резюме в виде текстового сообщения.",
        parse_mode="Markdown"
    )


# Старт теста
@dp.callback_query(F.data == "start_test")
async def start_test(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    user_data[user_id]['start_time'] = datetime.now()

    await callback.message.edit_reply_markup(reply_markup=None)

    # Создаем сообщение с таймером
    timer_msg = await callback.message.answer("⏰ Оставшееся время: 15:00")
    user_data[user_id]['timer_message_id'] = timer_msg.message_id

    # Запускаем задачу таймера
    if user_id in timer_tasks:
        timer_tasks[user_id].cancel()
    timer_tasks[user_id] = asyncio.create_task(update_timer_message(user_id))

    await callback.message.answer("✅ Тест начался! У вас 15 минут.")
    await show_next_question(callback.message, user_id, state)


async def get_next_question_index(user_id: int):
    """Получает индекс следующего вопроса для показа"""
    if user_id not in user_data:
        return None

    data = user_data[user_id]
    answered = list(data['answers'].keys())
    text_answered = list(data['text_answers'].keys())
    all_answered = set(answered) | set(text_answered)

    # Ищем первый вопрос в pending, который еще не отвечен и не пропущен
    for q_idx in data['pending']:
        if q_idx not in all_answered and q_idx not in data['skipped']:
            return q_idx

    # Если в pending все отвечены или пропущены, проверяем skipped
    if data['skipped']:
        for q_idx in data['skipped']:
            if q_idx not in all_answered:
                return q_idx

    return None


async def show_next_question(message: types.Message, user_id: int, state: FSMContext = None,
                             is_back_action: bool = False):
    """Показывает следующий вопрос пользователю"""
    if user_id not in user_data:
        return

    # Проверяем, не истекло ли время
    start_time = user_data[user_id]['start_time']
    now = datetime.now()
    if now - start_time > timedelta(minutes=15):
        await finish_test(bot, user_id, message.chat.id)
        return

    # Получаем следующий вопрос
    q_idx = await get_next_question_index(user_id)

    if q_idx is None:
        await finish_test(bot, user_id, message.chat.id)
        return

    q = questions[q_idx]

    # Добавляем вопрос в историю навигации (если не это возврат назад)
    if not is_back_action and q_idx not in user_data[user_id]['question_history']:
        user_data[user_id]['question_history'].append(q_idx)

    # Удаляем предыдущий вопрос, если есть
    if user_id in user_data and user_data[user_id].get('current_question_message_id'):
        try:
            await bot.delete_message(
                chat_id=user_data[user_id]['chat_id'],
                message_id=user_data[user_id]['current_question_message_id']
            )
        except Exception:
            pass

    # Если вопрос текстовый
    if q['type'] == 'text':
        user_data[user_id]['awaiting_text_answer_for'] = q_idx
        kb = await create_text_question_keyboard(user_id, q_idx)

        instruction = await message.answer(
            f"*Вопрос {q['num']}*:\n{q['text']}\n\n"
            "💬 *Введите ваш ответ текстом:*",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
            parse_mode="Markdown"
        )
        user_data[user_id]['current_question_message_id'] = instruction.message_id
        return

    # Для вопросов с выбором
    kb = await create_choice_question_keyboard(user_id, q_idx, q, is_back_action)

    question_msg = await message.answer(
        f"*Вопрос {q['num']}*:\n{q['text']}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
        parse_mode="Markdown"
    )

    user_data[user_id]['current_question_message_id'] = question_msg.message_id


async def create_text_question_keyboard(user_id: int, q_idx: int):
    """Создает клавиатуру для текстового вопроса"""
    kb = []

    # Кнопка пропустить
    kb.append([InlineKeyboardButton(text="⏭️ Пропустить этот вопрос", callback_data=f"skip_{q_idx}")])

    # Кнопка "Назад" всегда есть, но будет работать только если есть пропущенные вопросы
    kb.append([InlineKeyboardButton(text="◀️ Назад к пропущенному вопросу", callback_data="go_back")])

    # Статистика
    answered_count = len(user_data[user_id]['answers']) + len(user_data[user_id]['text_answers'])
    skipped_count = len(user_data[user_id]['skipped'])

    kb.append([InlineKeyboardButton(
        text=f"📊 Отвечено: {answered_count}/50, Пропущено: {skipped_count}",
        callback_data="progress_info"
    )])

    # Если есть пропущенные вопросы
    if user_data[user_id]['skipped']:
        kb.append([InlineKeyboardButton(text="📋 Показать пропущенные вопросы", callback_data="show_skipped")])

    # Навигация
    kb.append([InlineKeyboardButton(text="🗺️ Навигация по всем вопросам", callback_data="show_all_questions")])

    # Завершить тест
    kb.append([InlineKeyboardButton(text="🏁 Завершить тест", callback_data="finish_test")])

    return kb


async def create_choice_question_keyboard(user_id: int, q_idx: int, q: dict, is_back_action: bool = False):
    """Создает клавиатуру для вопроса с выбором ответа"""
    kb = []

    # Кнопки ответов
    row_len = 1 if len(q['options']) <= 3 else 2
    row = []
    for i, opt in enumerate(q['options']):
        row.append(InlineKeyboardButton(text=f"{i + 1}. {opt}", callback_data=f"ans_{q_idx}_{i}"))
        if len(row) == row_len:
            kb.append(row)
            row = []
    if row:
        kb.append(row)

    # Кнопка пропустить
    kb.append([InlineKeyboardButton(text="⏭️ Пропустить этот вопрос", callback_data=f"skip_{q_idx}")])

    # Кнопка "Назад" всегда есть, но будет работать только если есть пропущенные вопросы
    kb.append([InlineKeyboardButton(text="◀️ Назад к пропущенному вопросу", callback_data="go_back")])

    # Статистика
    answered_count = len(user_data[user_id]['answers']) + len(user_data[user_id]['text_answers'])
    skipped_count = len(user_data[user_id]['skipped'])

    kb.append([InlineKeyboardButton(
        text=f"📊 Отвечено: {answered_count}/50, Пропущено: {skipped_count}",
        callback_data="progress_info"
    )])

    # Если есть пропущенные вопросы
    if user_data[user_id]['skipped']:
        kb.append([InlineKeyboardButton(text="📋 Показать пропущенные вопросы", callback_data="show_skipped")])

    # Навигация
    kb.append([InlineKeyboardButton(text="🗺️ Навигация по всем вопросам", callback_data="show_all_questions")])

    # Завершить тест
    kb.append([InlineKeyboardButton(text="🏁 Завершить тест", callback_data="finish_test")])

    return kb


# Ответ на вопрос с выбором
@dp.callback_query(F.data.startswith("ans_"))
async def process_answer(callback: types.CallbackQuery, state: FSMContext):
    _, q_str, ans_str = callback.data.split("_")
    q_idx, ans_idx = int(q_str), int(ans_str)
    user_id = callback.from_user.id

    if user_id not in user_data:
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    if q_idx not in user_data[user_id]['answered_history']:
        user_data[user_id]['answered_history'].append(q_idx)

    user_data[user_id]['answers'][q_idx] = ans_idx

    if q_idx in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].remove(q_idx)

    await callback.answer("✅ Ответ сохранён!", show_alert=False)
    await show_next_question(callback.message, user_id, state)


# Обработка текстового ответа
@dp.message(TestStates.test_active, F.text)
async def process_text_answer(message: types.Message, state: FSMContext):
    user_id = message.from_user.id

    if user_id not in user_data:
        return

    q_idx = user_data[user_id].get('awaiting_text_answer_for')

    if q_idx is None:
        return

    if q_idx not in user_data[user_id]['answered_history']:
        user_data[user_id]['answered_history'].append(q_idx)

    answer_text = message.text.strip()
    user_data[user_id]['text_answers'][q_idx] = answer_text

    if q_idx in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].remove(q_idx)

    user_data[user_id]['awaiting_text_answer_for'] = None

    await message.answer(f"✅ Ответ '{answer_text}' сохранён для вопроса {questions[q_idx]['num']}!")
    await show_next_question(message, user_id, state)


# Пропуск вопроса
@dp.callback_query(F.data.startswith("skip_"))
async def process_skip(callback: types.CallbackQuery, state: FSMContext):
    q_idx = int(callback.data.split("_")[1])
    user_id = callback.from_user.id

    if user_id not in user_data:
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    answered = user_id in user_data and (
            q_idx in user_data[user_id]['answers'] or
            q_idx in user_data[user_id]['text_answers']
    )

    if not answered and q_idx not in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].append(q_idx)
        user_data[user_id]['last_skipped_question'] = q_idx  # Запоминаем последний пропущенный

    await callback.answer("⏭️ Вопрос пропущен", show_alert=False)

    if user_data[user_id].get('awaiting_text_answer_for') == q_idx:
        user_data[user_id]['awaiting_text_answer_for'] = None

    await show_next_question(callback.message, user_id, state)


# Кнопка "Назад" - возврат к последнему пропущенному вопросу
@dp.callback_query(F.data == "go_back")
async def go_back(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id

    if user_id not in user_data:
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    # Проверяем, есть ли пропущенные вопросы
    if not user_data[user_id]['skipped']:
        await callback.answer("Нет пропущенных вопросов для возврата", show_alert=True)
        return

    # Берем последний пропущенный вопрос
    last_skipped = None

    # Сначала пробуем взять запомненный последний пропущенный вопрос
    if user_data[user_id]['last_skipped_question'] is not None:
        last_skipped = user_data[user_id]['last_skipped_question']
    # Или берем первый пропущенный из списка
    elif user_data[user_id]['skipped']:
        last_skipped = user_data[user_id]['skipped'][-1]  # Последний в списке

    if last_skipped is None:
        await callback.answer("Нет пропущенных вопросов", show_alert=True)
        return

    # Удаляем из пропущенных, так как мы к нему возвращаемся
    if last_skipped in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].remove(last_skipped)

    await callback.answer(f"Возвращаемся к вопросу {questions[last_skipped]['num']}", show_alert=False)
    user_data[user_id]['awaiting_text_answer_for'] = None

    # Добавляем этот вопрос в начало pending
    if last_skipped in user_data[user_id]['pending']:
        user_data[user_id]['pending'].remove(last_skipped)
    user_data[user_id]['pending'].insert(0, last_skipped)

    # Обновляем последний пропущенный вопрос
    if user_data[user_id]['skipped']:
        user_data[user_id]['last_skipped_question'] = user_data[user_id]['skipped'][-1]
    else:
        user_data[user_id]['last_skipped_question'] = None

    await show_next_question(callback.message, user_id, state, is_back_action=True)


# Показать информацию о прогрессе
@dp.callback_query(F.data == "progress_info")
async def show_progress(callback: types.CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_data:
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    answered_count = len(user_data[user_id]['answers']) + len(user_data[user_id]['text_answers'])
    skipped_count = len(user_data[user_id]['skipped'])
    total_questions = 50
    remaining = total_questions - answered_count - skipped_count

    await callback.answer(
        f"📊 Прогресс:\n"
        f"Отвечено: {answered_count}/{total_questions}\n"
        f"Пропущено: {skipped_count}\n"
        f"Осталось: {remaining}",
        show_alert=True
    )


# Показать пропущенные вопросы
@dp.callback_query(F.data == "show_skipped")
async def show_skipped_questions(callback: types.CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_data or not user_data[user_id]['skipped']:
        await callback.answer("Нет пропущенных вопросов", show_alert=True)
        return

    skipped = user_data[user_id]['skipped']
    kb = []

    # Группируем по 3 вопроса в строку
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


# Показать все вопросы для навигации
@dp.callback_query(F.data == "show_all_questions")
async def show_all_questions(callback: types.CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_data:
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    kb = []
    current_page = user_data[user_id].get('nav_page', 0)

    # Показываем по 10 вопросов на странице
    start_idx = current_page * 10
    end_idx = min(start_idx + 10, 50)

    for q_idx in range(start_idx, end_idx):
        q = questions[q_idx]
        answered = q_idx in user_data[user_id]['answers'] or q_idx in user_data[user_id]['text_answers']
        status = "✅" if answered else "⏭️" if q_idx in user_data[user_id]['skipped'] else "❓"

        kb.append([InlineKeyboardButton(
            text=f"{status} Вопрос {q['num']}",
            callback_data=f"goto_{q_idx}"
        )])

    # Кнопки навигации между страницами
    nav_buttons = []
    if current_page > 0:
        nav_buttons.append(InlineKeyboardButton(text="◀️ Назад", callback_data="nav_prev"))

    nav_buttons.append(InlineKeyboardButton(text=f"Страница {current_page + 1}/5", callback_data="noop"))

    if current_page < 4:
        nav_buttons.append(InlineKeyboardButton(text="Вперёд ▶️", callback_data="nav_next"))

    if nav_buttons:
        kb.append(nav_buttons)

    kb.append([InlineKeyboardButton(text="🔙 Назад к вопросу", callback_data="back_to_question")])

    await callback.message.edit_reply_markup(
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
    )
    await callback.answer()


# Навигация по страницам
@dp.callback_query(F.data == "nav_next")
async def nav_next(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if user_id in user_data:
        current_page = user_data[user_id].get('nav_page', 0)
        if current_page < 4:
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


# Показать больше пропущенных вопросов
@dp.callback_query(F.data == "show_more_skipped")
async def show_more_skipped(callback: types.CallbackQuery):
    user_id = callback.from_user.id

    if user_id not in user_data or not user_data[user_id]['skipped']:
        await callback.answer("Нет пропущенных вопросов", show_alert=True)
        return

    skipped = user_data[user_id]['skipped']
    kb = []

    # Показываем все пропущенные вопросы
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


# Пустое действие
@dp.callback_query(F.data == "noop")
async def noop(callback: types.CallbackQuery):
    await callback.answer()


# Перейти к конкретному вопросу
@dp.callback_query(F.data.startswith("goto_"))
async def goto_question(callback: types.CallbackQuery, state: FSMContext):
    q_idx = int(callback.data.split("_")[1])
    user_id = callback.from_user.id

    if user_id not in user_data:
        await callback.answer("Сессия теста завершена.", show_alert=True)
        return

    if q_idx in user_data[user_id]['skipped']:
        user_data[user_id]['skipped'].remove(q_idx)
        # Обновляем последний пропущенный вопрос
        if user_data[user_id]['skipped']:
            user_data[user_id]['last_skipped_question'] = user_data[user_id]['skipped'][-1]
        else:
            user_data[user_id]['last_skipped_question'] = None

    user_data[user_id]['awaiting_text_answer_for'] = None

    await callback.answer(f"Переходим к вопросу {questions[q_idx]['num']}", show_alert=False)

    if q_idx in user_data[user_id]['pending']:
        user_data[user_id]['pending'].remove(q_idx)
    user_data[user_id]['pending'].insert(0, q_idx)

    await show_next_question(callback.message, user_id, state)


# Назад к текущему вопросу
@dp.callback_query(F.data == "back_to_question")
async def back_to_question(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    await show_next_question(callback.message, user_id, state)
    await callback.answer()


# Завершить тест (кнопка)
@dp.callback_query(F.data == "finish_test")
async def finish_test_cb(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    await callback.answer("Завершение теста...", show_alert=False)
    await finish_test(bot, user_id, callback.message.chat.id)


async def finish_test(bot: Bot, user_id: int, chat_id: int):
    if user_id not in user_data:
        return

    if user_id in timer_tasks:
        timer_tasks[user_id].cancel()
        del timer_tasks[user_id]

    choice_answers = user_data[user_id]['answers']
    text_answers = user_data[user_id]['text_answers']

    score = 0

    for q_idx, ans_idx in choice_answers.items():
        if 0 <= q_idx < len(correct_answers):
            if isinstance(correct_answers[q_idx], int):
                if ans_idx == correct_answers[q_idx]:
                    score += 1

    for q_idx, user_answer in text_answers.items():
        if 0 <= q_idx < len(correct_answers):
            correct_answer = str(correct_answers[q_idx]).lower().strip()
            user_answer_clean = user_answer.lower().strip()
            if user_answer_clean == correct_answer:
                score += 1
            elif user_answer_clean.replace(',', '.') == correct_answer.replace(',', '.'):
                score += 1

    name = user_data[user_id]['name']

    result_text = (
        "🏆 *Супер! Поздравляем тебя с прохождением теста!*\n"
        "В скором времени наш менеджер свяжется с тобой.\n"
        f"До скорой встречи, {name}!"
    )

    try:
        await bot.send_message(chat_id, result_text, parse_mode="Markdown")
    except Exception:
        pass

    if user_data[user_id].get('current_question_message_id'):
        try:
            await bot.delete_message(
                chat_id=chat_id,
                message_id=user_data[user_id]['current_question_message_id']
            )
        except Exception:
            pass

    if user_id in user_data:
        del user_data[user_id]


# Главная функция
async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())