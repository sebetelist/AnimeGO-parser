import hashlib
import os
import subprocess
import sys


# --- Автоматическая подготовка окружения (только стандартная библиотека) ---
# При запуске скрипт сам создаёт папку venv рядом с собой (или пересоздаёт её,
# если она сломана, например скопирована с другого компьютера), ставит туда
# библиотеки из requirements.txt и перезапускает себя уже из venv.

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(BASE_DIR, "venv")
REQUIREMENTS = os.path.join(BASE_DIR, "requirements.txt")
REQUIREMENTS_MARKER = os.path.join(VENV_DIR, ".requirements.sha256")


def venv_python():
    if os.name == "nt":
        return os.path.join(VENV_DIR, "Scripts", "python.exe")
    return os.path.join(VENV_DIR, "bin", "python")


def running_in_project_venv():
    return os.path.normcase(os.path.realpath(sys.prefix)) == os.path.normcase(os.path.realpath(VENV_DIR))


def venv_works(python):
    if not os.path.exists(python):
        return False
    try:
        result = subprocess.run([python, "-c", "import sys"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def requirements_hash():
    with open(REQUIREMENTS, "rb") as file:
        return hashlib.sha256(file.read()).hexdigest()


def ensure_venv():
    python = venv_python()

    if not venv_works(python):
        print("Первый запуск: создаю виртуальное окружение venv...", flush=True)
        subprocess.check_call([sys.executable, "-m", "venv", "--clear", VENV_DIR])

    wanted = requirements_hash()
    try:
        with open(REQUIREMENTS_MARKER, encoding="utf-8") as file:
            installed = file.read().strip()
    except OSError:
        installed = None

    if installed != wanted:
        print("Устанавливаю библиотеки (нужен интернет, это займёт минуту)...", flush=True)
        subprocess.check_call([python, "-m", "pip", "install", "--disable-pip-version-check",
                               "-q", "-r", REQUIREMENTS])
        with open(REQUIREMENTS_MARKER, "w", encoding="utf-8") as file:
            file.write(wanted)

    return python


if __name__ == "__main__":
    try:
        project_python = ensure_venv()
    except (subprocess.CalledProcessError, OSError) as error:
        print(f"\nНе получилось подготовить окружение: {error}")
        print("Проверьте подключение к интернету и запустите программу ещё раз.")
        sys.exit(1)

    if not running_in_project_venv():
        try:
            sys.exit(subprocess.call([project_python, os.path.abspath(__file__), *sys.argv[1:]]))
        except KeyboardInterrupt:
            sys.exit(130)


# --- Парсер ---

from bs4 import BeautifulSoup
from random import uniform
import requests
import json
import csv
import time


# Соединение со страницей animego
def fetch_page_data(page):
    url = f'https://animego.me/anime/{page}'
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; rv:129.0) Gecko/20100101 Firefox/129.0",
        "Accept": "*/*"
    }
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    return response.text


# Парсинг и получение данных со страницы
def parse_anime_data(page_content):
    soup = BeautifulSoup(page_content, 'lxml')
    anime_blocks = soup.find_all('div', class_='ani-list__item')
    anime_data_list = []

    for anime in anime_blocks:
        title_div = anime.find('div', class_='ani-list__item-title')
        link_tag = title_div.find('a') if title_div else None
        if not link_tag:
            continue

        title = link_tag.text.strip()
        url = link_tag['href']

        desc_tag = anime.find('div', class_='ani-list__item-description')
        description = desc_tag.text.strip() if desc_tag else ''

        genres_container = anime.find('div', class_='ani-list__item-genres')
        genres = []
        if genres_container:
            for a in genres_container.find_all('a', class_='ani-list__item-genres__link'):
                if '/anime/genre/' in a.get('href', ''):
                    genres.append(a.text.strip())

        anime_data_list.append({
            "Title": title,
            "Genres": ', '.join(genres),
            "Description": description,
            "URL": url
        })

    return anime_data_list


# Запись в файлы json и csv 
def clear_files(json_filename, csv_filename):
    # Создаем директорию, если она не существует
    os.makedirs(os.path.dirname(json_filename), exist_ok=True)
    os.makedirs(os.path.dirname(csv_filename), exist_ok=True)

    # Очищаем JSON файл
    open(json_filename, 'w').close()

    # Очищаем CSV файл
    open(csv_filename, 'w').close()

def collect_all_anime_data(num_pages, json_filename, csv_filename):
    # Очищаем файлы перед началом сбора данных
    clear_files(json_filename, csv_filename)

    all_anime_data = []

    csv_file_exists = os.path.exists(csv_filename)
    for page in range(1, num_pages + 1):
        print(f"Соединение со страницей {page}...")
        page_content = fetch_page_data(page)
        if page_content is None:
            print(f"Страница {page} не найдена. Выход...")
            break

        page_data = parse_anime_data(page_content)
        print(f"  Найдено тайтлов: {len(page_data)}")
        if not page_data:
            print("Пустая страница или конец каталога. Останавливаюсь...")
            break

        all_anime_data.extend(page_data)
        
        # Записываем обновленные данные в JSON файл
        with open(json_filename, 'w', encoding='utf-8') as file:
            json.dump(all_anime_data, file, indent=4, ensure_ascii=False)
        
        # Записываем данные в CSV файл постранично
        with open(csv_filename, 'a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            
            # Записываем заголовки только если файл пуст
            if not csv_file_exists:
                writer.writerow(['#', 'Title', 'Genres', 'Description', 'URL'])
                csv_file_exists = True
            
            # Записываем данные текущей страницы
            start_index = len(all_anime_data) - len(page_data) + 1
            for i, anime in enumerate(page_data, start=start_index):
                writer.writerow([i, anime['Title'], anime['Genres'], anime['Description'], anime['URL']])
        
        time.sleep(uniform(0.2, 0.4))  # Задержка между запросами(антибот), можно менять

# Запуск сбора данных
if __name__ == "__main__":
    data_dir = os.path.join(BASE_DIR, "anime-data")
    try:
        collect_all_anime_data(1000, os.path.join(data_dir, "anime.json"), os.path.join(data_dir, "anime.csv"))
    except requests.exceptions.HTTPError:
        print("Конец списка.")
    except requests.exceptions.ConnectionError:
        print("\nНет соединения с сайтом. Проверьте интернет и запустите ещё раз.")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nОстановлено.")
    print(f"\nДанные сохранены в папке: {data_dir}")