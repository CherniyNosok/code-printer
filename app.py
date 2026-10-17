import os
import subprocess
from flask import Flask, render_template, request, jsonify
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration
from datetime import datetime
import win32api
import win32print

app = Flask(__name__)
font_config = FontConfiguration()

SEND_TO_PRINTER = True
PRINTS_DIR = 'prints'

if not os.path.exists(PRINTS_DIR):
    os.makedirs(PRINTS_DIR)

def generate_pdf_from_code(team_id: str, code: str) -> bytes:
    """
    Генерирует PDF-файл в виде байтов из кода и team_id.
    
    :param team_id: Description
    :type team_id: str
    :param code: Description
    :type code: str
    :return: Description
    :rtype: bytes
    """

    escaped_code = code.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('\n', '<br>')

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Code Print - {team_id}</title>
        <style>
            @page {{
                size: A4;
                margin: 1cm;
                @bottom-left {{
                    content: "Team: {team_id}";
                    font-family: sans-serif;
                    font-size: 10pt;
                }}
                @bottom-right {{
                    content: "Page " counter(page);
                    font-family: sans-serif;
                    font-size: 10pt;
                }}
            }}

            body {{
                font-family: 'Courier New', Courier, monospace; /* Моноширинный шрифт */
                font-size: 10pt; /* Размер шрифта для печати */
                white-space: pre-wrap; /* Сохраняет пробелы и перенос строк */
                word-wrap: break-word; /* Перенос длинных строк */
                margin: 0;
            }}

            .code-block {{
                line-height: 1.2;
            }}
        </style>
    </head>
    <body>
        <div class="code-block">{escaped_code}</div>
    </body>
    </html>
    """

    return HTML(string=html_content).write_pdf()
    #return HTML(string=html_content, font_config=font_config).write_pdf()

def send_to_default_printer(pdf_bytes: bytes, filename: str) -> bool:
    """
    Отправляет PDF-файл на принтер по умолчанию (зависит от ОС).
    Для простоты и переносимости часто проще сохранить файл.
    
    :param pdf_bytes: Description
    :type pdf_bytes: bytes
    :param filename: Description
    :type filename: str
    :return: Description
    :rtype: bool
    """

    temp_path = os.path.join(PRINTS_DIR, filename)

    try:
        with open(temp_path, 'wb') as f:
            f.write(pdf_bytes)

        print(f"DEBUG: PDF сохранен как {temp_path}. Попытка печати...")

        if os.name == 'nt': # Windows
            try:
                printer_name = win32print.GetDefaultPrinter()
                
                hPrinter = win32print.OpenPrinter(printer_name)
                try:
                    hJob = win32print.StartDocPrinter(hPrinter, 1, (filename, None, "RAW"))
                    win32print.StartPagePrinter(hPrinter)
                    
                    with open(temp_path, "rb") as f:
                        pdf_data = f.read()
                        win32print.WritePrinter(hPrinter, pdf_data)
                        
                    win32print.EndPagePrinter(hPrinter)
                    win32print.EndDocPrinter(hPrinter)
                finally:
                    win32print.ClosePrinter(hPrinter)
                        
            except Exception as e:
                print(f"ERROR: Ошибка прямой печати через win32print: {e}")
        elif os.uname()[0] == 'Linux':
            subprocess.run(['lpr', temp_path], check=True)
        elif os.uname()[0] == 'Darwin': #MacOS
            subprocess.run(['lp', temp_path], check=True)
        else:
            print("WARNING: Печать не поддерживается на этой ОС. Файл сохранен")
            return True
        
        return True
    except subprocess.CalledProcessError as e:
        print(f"ERROR: Ошибка при отправке на принтер: {e}")
        return False
    except Exception as e:
        print(f"ERROR: Непредвиненная ошибка печати: {e}")
        return False
    
@app.route('/')
def index():
    """
    Главная страница с формой.
    """
    return render_template('index.html')

@app.route('/print', methods=['POST'])
def print_code():
    """
    Обрабатывает запрос на печать.
    """
    try:
        data = request.get_json()
        team_id = data.get('team_id', '').strip()
        code = data.get('code', '').strip()

        if not team_id or not code:
            return jsonify({
                'status': 'error',
                'message': 'Поля Team ID и Код обязательны.'
            }), 400

        pdf_bytes = generate_pdf_from_code(team_id, code)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{team_id}_{timestamp}.pdf"

        print_success = False

        if SEND_TO_PRINTER:
            print_success = send_to_default_printer(pdf_bytes, filename)
        else:
            try:
                with open(os.path.join(PRINTS_DIR, filename), 'wb') as f:
                    f.write(pdf_bytes)
                print_success = True
                print(f"INFO: Файл успешно сохранен: {filename}")
            except Exception as e:
                print(f"ERROR: Ошибка сохранения файла: {e}")
                print_success = False

        if print_success:
            return jsonify({
                'status': 'success',
                'message': 'Заявка на печать отправлена.',
                'team_id': team_id
            }), 200
        else:
            return jsonify({
                'status': 'error',
                'message': 'Не удалось отправить документ на печать/сохранить файл.'
            }), 500
    
    except Exception as e:
        print(f"CRITICAL ERROR: {e}")
        return jsonify({
            'status': 'error',
            'message': f'Внутренная ошибка сервера: {e}'
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)