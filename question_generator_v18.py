import random
import json
import re
import string
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from pathlib import Path
import shutil
import subprocess
import tempfile
import os
import sys
from fractions import Fraction
from dataclasses import dataclass

FRACTIONS = sorted({Fraction(p, q) for p in range(1, 6)
                    for q in range(2, 6) if Fraction(p, q).denominator != 1})
Z = [i for i in range(-5, 6) if i]
DOMAINS = {
    '{-1}': [-1],
    '正整數 [1,5]': list(range(1, 6)),
    '正整數 [1,10]': list(range(1, 11)),
    '負整數 [-5,-1]': list(range(-5, 0)),
    '非零整數 [-5,5]': Z,
    '非零整數 [-10,10]': [i for i in range(-10, 11) if i],
    '正簡單分數': FRACTIONS,
    '正負簡單分數': sorted(FRACTIONS + [-f for f in FRACTIONS]),
    '整數與簡單分數': Z + FRACTIONS + [-f for f in FRACTIONS],
}

@dataclass
class Node:
    kind: str
    value: object = None
    left: object = None
    right: object = None

# 支援 + - * / ^、隱含乘法、括號、大括號、\frac、\cdot、\times、\div。
TOKEN = re.compile(r'\\[A-Za-z]+|[A-Za-z]|\d+|[+\-*/^(){}]')

class BalancedSampler:
    """One instance per question; independent shuffled bags per symbol."""
    def __init__(self, rng, targets=()):
        self.rng = rng
        self.targets = set(targets)
        self.bags = {}

    def choice(self, symbol, domain):
        if symbol not in self.targets:
            return self.rng.choice(domain)
        values = tuple(dict.fromkeys(domain))
        if not values:
            raise ValueError('抽樣集合不得為空')
        key = (symbol, values)
        bag = self.bags.setdefault(key, [])
        if not bag:
            bag.extend(values)
            self.rng.shuffle(bag)
        return bag.pop()


def parse_targets(text):
    targets = re.sub(r'[\s,，]+', '', text)
    if any(c not in string.ascii_letters for c in targets):
        raise ValueError('均衡抽樣對象僅接受英文字母')
    return set(targets)


class Parser:
    def __init__(self, template, domain, algebra_placeholders='',
                 algebra_domain=('x', 'x^2', 'x^{-1}', '1'), rng=random, balanced_targets=(), symbol_domains=None):
        self.tokens = TOKEN.findall(re.sub(r'\s+', '', template))
        if ''.join(self.tokens) != re.sub(r'\s+', '', template):
            raise ValueError('模板含有不支援的符號')
        self.i = 0
        self.domain = domain
        self.symbol_domains = symbol_domains or {}
        self.algebra_placeholders = set(algebra_placeholders)
        self.algebra_domain = algebra_domain
        self.rng = rng
        self.sampler = BalancedSampler(rng, balanced_targets)
        if 's' in self.algebra_placeholders:
            raise ValueError('s 保留為隨機正負運算符')

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self, expected=None):
        t = self.peek()
        if t is None or (expected is not None and t != expected):
            raise ValueError(f'模板語法錯誤：預期 {expected or "元素"}')
        self.i += 1
        return t

    def parse(self):
        n = self.expr()
        if self.peek() is not None:
            raise ValueError('模板有多餘符號')
        return n

    def expr(self):
        n = self.product()
        while self.peek() in ('+', '-', 's'):
            op = self.take()
            if op == 's':
                op = self.sampler.choice('s', ('+', '-'))
            n = Node('bin', op, n, self.product())
        return n

    def product(self):
        n = self.unary()
        while True:
            t = self.peek()
            if t in ('*', '/', r'\cdot', r'\times', r'\div'):
                n = Node('bin', self.take(), n, self.unary())
            elif t and t != 's' and (t in ('(', '{', r'\frac') or t.isalnum()):
                n = Node('bin', 'implicit', n, self.unary())
            else:
                return n

    def unary(self):
        if self.peek() in ('+', '-', 's'):
            op = self.take()
            if op == 's':
                op = self.sampler.choice('s', ('+', '-'))
            return Node('unary', op, self.unary())
        return self.power()

    def power(self):
        n = self.atom()
        if self.peek() == '^':
            self.take()
            n = Node('power', None, n, self.unary())
        return n

    def atom(self):
        t = self.take()
        if t in ('(', '{'):
            n = self.expr()
            self.take(')' if t == '(' else '}')
            return Node('group' if t == '(' else 'brace', None, n)
        if t == r'\frac':
            self.take('{'); a = self.expr(); self.take('}')
            self.take('{'); b = self.expr(); self.take('}')
            return Node('frac', None, a, b)
        if t == 's':
            raise ValueError('s 必須搭配運算元')
        if t.isdigit():
            return Node('num', Fraction(t))
        if len(t) == 1 and t in string.ascii_letters:
            if t in self.symbol_domains:
                kind, values = self.symbol_domains[t]
                v = self.sampler.choice(t, values)
                if kind == "number" or v == "1":
                    return Node("num", Fraction(v))
                return Node("alg", v)
            if t in self.algebra_placeholders:
                v = self.sampler.choice(t, self.algebra_domain)
                if v == '1':
                    return Node('num', Fraction(1))
                return Node('alg', v)
            return Node('num', Fraction(self.sampler.choice(t, self.domain)))
        raise ValueError(f'不支援的元素：{t}')


def number_latex(n):
    sign = '-' if n < 0 else ''
    n = abs(n)
    return sign + (str(n.numerator) if n.denominator == 1 else
                   rf'\frac{{{n.numerator}}}{{{n.denominator}}}')


def normalize_expression(node, probability=0.8, rng=random):
    """結構化標準化並輸出 LaTeX；每個可選位置獨立抽樣。"""
    if not 0 <= probability <= 1:
        raise ValueError('概率必須介於 0 和 1')

    def chance():
        return rng.random() < probability

    def render(n):
        k = n.kind
        if k == 'num': return number_latex(n.value)
        if k in ('var', 'alg'): return n.value
        if k == 'group': return '(' + render(n.left) + ')'
        if k == 'brace': return '{' + render(n.left) + '}'
        if k == 'unary':
            s = render(n.left)
            if n.value == '+' and chance():
                return s
            return n.value + ('(' + s + ')' if s.startswith(('-', '+')) else s)
        if k == 'frac':
            return rf'\frac{{{render(n.left)}}}{{{render(n.right)}}}'
        if k == 'power':
            base = render(n.left)
            if base.startswith(('-', '+')) or (n.left.kind == 'num' and n.left.value.denominator != 1) or (n.left.kind == 'alg' and '^' in base):
                base = '(' + base + ')'
            exponent = render(n.right.left if n.right.kind == 'brace' else n.right)
            return base + '^{' + exponent + '}'
        a, b, op = n.left, n.right, n.value
        # 數字係數乘以負一次方，直接整合成分式（可選）。
        reciprocal = b.kind == 'alg' and re.fullmatch(r'[A-Za-z]\^\{-1\}', b.value)
        if b.kind == 'power' and b.left.kind == 'var':
            e = b.right.left if b.right.kind == 'brace' else b.right
            if e.kind == 'unary' and e.value == '-' and e.left.kind == 'num' and e.left.value == 1:
                reciprocal = True
            if e.kind == 'num' and e.value == -1:
                reciprocal = True
        if op == 'implicit' and a.kind == 'num' and reciprocal:
            if chance():
                c = a.value
                v = b.value[0] if b.kind == 'alg' else b.left.value
                d = v if c.denominator == 1 else str(c.denominator) + v
                return ('-' if c < 0 else '') + rf'\frac{{{abs(c.numerator)}}}{{{d}}}'
        s, t = render(a), render(b)
        if op in ('+', '-'):
            if t.startswith('-'):
                if chance(): return s + ('-' if op == '+' else '+') + t[1:]
                return s + op + '(' + t + ')'
            if t.startswith('+'):
                return s + op + '(' + t + ')'
            return s + op + t
        # 係數 ±1，只有代數或括號因子才省略。
        symbolic = b.kind in ('var', 'alg', 'group', 'power', 'brace')
        if op == 'implicit' and a.kind == 'num' and abs(a.value) == 1 and symbolic and not reciprocal:
            if chance(): return ('-' if a.value < 0 else '') + t
        if op in ('implicit', '*', r'\cdot', r'\times') and b.kind == 'num' and b.value == 1:
            if chance(): return s
        # / 固定輸出分式，不受標準化概率影響。
        if op == '/':
            return rf'\frac{{{s}}}{{{t}}}'
        # 不可省略的乘號與負數括號。
        if t.startswith(('-', '+')): t = '(' + t + ')'
        if op == 'implicit':
            # 右側為數字、分數或分式時明確顯示乘號。
            op = r'\cdot ' if b.kind in ('num', 'frac') else ''
            # 左側為乘積時仍避免兩個數字連接。
            if b.kind == 'power' and b.left.kind == 'num': op = r'\cdot '
        elif op == '*': op = r'\times '
        else: op += ' '
        return s + op + t

    return render(node)


def generate_questions(count, domain, template, probability=0.8,
                       algebra_placeholders='', algebra_domain=('x', 'x^2', 'x^{-1}', '1'), rng=random,
                       balanced_targets=(), symbol_domains=None):
    if count <= 0 or not domain:
        raise ValueError('題數與數字定義域不得為空')
    result = []
    for _ in range(count):
        node = Parser(template, domain, algebra_placeholders, algebra_domain, rng, balanced_targets, symbol_domains).parse()
        result.append(r'$$\makebox[\linewidth][l]{$\displaystyle ' + normalize_expression(node, probability, rng) + '$}$$')
    return '\n'.join(result)



# PDF 排版設定（單位 cm，字體單位 pt）
PDF_LAYOUT = {
    'paper': 'A4', 'direction': 'portrait', 'font_size': 8,
    'columns': 2,
    'margin_cm': {'top': 1.27, 'bottom': 1.27, 'left': 1.27, 'right': 1.27},
    'question_gap_cm': 2, 'questions_per_page': 20,
    'column_line': True, 'question_number': False,
    'alignment': 'left', 'right_column_offset_cm': 1.0, 'title': '',
}


def latex_document(text, layout=None):
    """固定每頁題數，左右欄依序排列；間距由 PDF_LAYOUT 控制。"""
    cfg = PDF_LAYOUT if layout is None else layout
    m = cfg['margin_cm']
    offset = float(cfg['right_column_offset_cm'])
    gap = float(cfg['question_gap_cm'])
    per_page = int(cfg['questions_per_page'])
    cols = int(cfg['columns'])
    if cols not in (1, 2) or per_page < 1 or gap < 0 or offset < 0:
        raise ValueError('排版參數不合法')
    questions = []
    for line in text.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if not (line.startswith('$$') and line.endswith('$$')):
            raise ValueError('每題須為獨立一行的 $$...$$ 格式')
        expr = line[2:-2]
        prefix = r'\makebox[\linewidth][l]{$\displaystyle '
        if expr.startswith(prefix) and expr.endswith('$}'):
            expr = expr[len(prefix):-2]
        questions.append(expr)
    if not questions:
        raise ValueError('請先生成題目')
    paper = cfg['paper'].lower() + 'paper'
    orientation = ',landscape' if cfg['direction'] == 'landscape' else ''
    font = float(cfg['font_size'])
    if font <= 0:
        raise ValueError('字體大小必須大於零')
    preamble = [
        r'\documentclass{article}',
        rf'\usepackage[{paper}{orientation},top={m["top"]}cm,bottom={m["bottom"]}cm,left={m["left"]}cm,right={m["right"]}cm]{{geometry}}',
        r'\usepackage{amsmath,amssymb}', r'\pagestyle{empty}',
        r'\setlength{\parindent}{0pt}', r'\setlength{\parskip}{0pt}',
        r'\newlength{\halfwidth}', r'\newlength{\rightwidth}',
        r'\begin{document}',
        rf'\fontsize{{{font:g}}}{{{font*1.2:g}}}\selectfont',
        r'\setlength{\halfwidth}{.5\textwidth}',
        rf'\setlength{{\rightwidth}}{{\dimexpr\halfwidth-{offset:g}cm\relax}}',
    ]
    body = []
    per_col = (per_page + cols - 1) // cols
    align = {'left': r'\raggedright', 'center': r'\centering', 'right': r'\raggedleft'}[cfg['alignment']]
    for start in range(0, len(questions), per_page):
        if start:
            body.append(r'\newpage')
        page = questions[start:start+per_page]
        if cfg['title']:
            body.append(r'\noindent\textbf{' + cfg['title'] + r'}\par\medskip')
        # 分隔線使用零寬度盒，避免改變兩欄的水平座標。
        body.append(r'\noindent')
        for col in range(cols):
            if col:
                if cfg['column_line']:
                    body.append(r'\makebox[0pt][c]{\raisebox{0pt}[0pt][0pt]{\rule[-\textheight]{0.4pt}{\textheight}}}%')
                body.append(rf'\hspace*{{{offset:g}cm}}%')
            width = r'\textwidth' if cols == 1 else (r'\halfwidth' if col == 0 else r'\rightwidth')
            body.extend([rf'\begin{{minipage}}[t]{{{width}}}', r'\vspace{0pt}', align])
            items = page[col*per_col:(col+1)*per_col]
            for i, expr in enumerate(items):
                label = f'{start+col*per_col+i+1}. ' if cfg['question_number'] else ''
                body.append(r'\noindent ' + label + r'$\displaystyle ' + expr + r'$\par')
                if i != len(items)-1:
                    body.append(rf'\vspace{{{gap:g}cm}}')
            body.append(r'\end{minipage}%')
        body.append(r'\par')
    return '\n'.join(preamble + body + [r'\end{document}', ''])


def export_pdf(text, destination):
    """以本機 pdflatex 編譯，成功後才寫入指定 PDF。"""
    source = latex_document(text)
    engine = shutil.which('pdflatex')
    if not engine:
        raise RuntimeError('找不到 pdflatex。請安裝 MiKTeX 或 TeX Live，並確認 PATH。')
    destination = Path(destination).resolve()
    with tempfile.TemporaryDirectory(prefix='math_questions_') as tmp:
        work = Path(tmp)
        (work / 'questions.tex').write_text(source, encoding='utf-8')
        result = subprocess.run(
            [engine, '-interaction=nonstopmode', '-halt-on-error',
             '-no-shell-escape', 'questions.tex'],
            cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding='utf-8', errors='replace', timeout=120,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0
        )
        pdf = work / 'questions.pdf'
        if result.returncode or not pdf.is_file():
            raise RuntimeError('LaTeX 編譯失敗：\n' + result.stdout[-3500:])
        shutil.copyfile(pdf, destination)
    return destination


def preview_pdf(text):
    """編譯目前結果並以系統預設 PDF 閱讀器開啟，不重新抽樣。"""
    # 每次使用獨立檔案，避免 Windows PDF 閱讀器鎖定舊檔。
    folder = Path(tempfile.mkdtemp(prefix='math_preview_'))
    try:
        pdf = export_pdf(text, folder / 'preview.pdf')
        if os.name == 'nt':
            os.startfile(str(pdf))
        else:
            subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(pdf)])
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return pdf


# 設定記憶：與程式放在同一資料夾，不儲存隨機生成的題目。
BASE_DIR = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
SETTINGS_PATH = BASE_DIR / 'question_generator_settings.json'
DEFAULT_SETTINGS = {
    'count': '20',
    'domain': '非零整數 [-5,5]',
    'algebra': 'x',
    'pool': 'x',
    'template': 'a(ax+a)+ax',
    'probability': '0.8',
    'random_mode': '真隨機',
    'seed': '',
    'balanced_targets': '',
    'symbol_table': '',
}


def table_rows(settings):
    raw = settings.get('symbol_table', '')
    if raw:
        rows = json.loads(raw)
        if not isinstance(rows, dict):
            raise ValueError('佔位符表格格式錯誤')
        return rows
    rows = {'*': ['number', settings.get('domain', DEFAULT_SETTINGS['domain'])]}
    for symbol in settings.get('algebra', 'x'):
        if symbol in string.ascii_letters and symbol != 's':
            rows[symbol] = ['algebra', settings.get('pool', 'x')]
    return rows


CUSTOM_SINGLE = '自訂單一數字'


def single_number_spec(text):
    """Validate and serialize one exact rational number."""
    try:
        return str(Fraction(text.strip()))
    except (ValueError, ZeroDivisionError):
        raise ValueError('請輸入單一有效數字，例如 -3、0、1/2 或 0.25') from None


def compile_table(rows):
    result = {}
    for symbol, (kind, spec) in rows.items():
        if symbol != '*' and (len(symbol) != 1 or symbol not in string.ascii_letters or symbol == 's'):
            raise ValueError('佔位符必須是單一英文字母，s 為保留符號')
        if kind == 'number':
            values = DOMAINS[spec] if spec in DOMAINS else tuple(Fraction(v.strip()) for v in spec.replace('，', ',').split(',') if v.strip())
        elif kind == 'algebra' and symbol != '*':
            values = tuple(re.sub(r'\^([-+]?\d+)', r'^{\1}', v.strip()) for v in spec.replace('，', ',').split(',') if v.strip())
            if any(not re.fullmatch(r'1|[A-Za-z](?:\^\{[-+]?\d+\})?', v) for v in values):
                raise ValueError('代數集合限單字母、整數次方或 1')
        else:
            raise ValueError('未知類型或預設列不是數字類型')
        if not values:
            raise ValueError('集合不得為空')
        result[symbol] = (kind, tuple(dict.fromkeys(values)))
    if '*' not in result:
        result['*'] = ('number', tuple(DOMAINS[DEFAULT_SETTINGS['domain']]))
    return result


def load_settings(path=None):
    path = SETTINGS_PATH if path is None else Path(path)
    settings = DEFAULT_SETTINGS.copy()
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if isinstance(data, dict):
            for key in settings:
                if isinstance(data.get(key), str):
                    settings[key] = data[key]
        if settings['random_mode'] not in ('真隨機', '偽隨機'):
            settings['random_mode'] = DEFAULT_SETTINGS['random_mode']
        if settings['domain'] not in DOMAINS:
            settings['domain'] = DEFAULT_SETTINGS['domain']
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings, path=None):
    path = SETTINGS_PATH if path is None else Path(path)
    data = {key: str(settings.get(key, default))
            for key, default in DEFAULT_SETTINGS.items()}
    # 原子替換，避免寫入中斷破壞原設定。
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                     dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(data, f, ensure_ascii=False, indent=4)
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


PRESETS_PATH = SETTINGS_PATH.with_name('question_generator_presets.json')


def load_presets(path=None):
    path = PRESETS_PATH if path is None else Path(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict) or any(not isinstance(v, dict) for v in data.values()):
        raise ValueError('Preset 設定檔格式錯誤')
    return {name: {k: str(v.get(k, default)) for k, default in DEFAULT_SETTINGS.items()}
            for name, v in data.items()}


def save_presets(presets, path=None):
    path = PRESETS_PATH if path is None else Path(path)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(presets, f, ensure_ascii=False, indent=4)
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def make_rng(mode, seed=''):
    """Seed controls reproducibility independently of sampling mode."""
    if mode not in ('真隨機', '偽隨機'):
        raise ValueError('未知的隨機模式')
    if not str(seed).strip():
        return random.SystemRandom()
    try:
        return random.Random(int(seed))
    except ValueError:
        raise ValueError('Seed 必須為整數或留空') from None


QUESTION_PRESETS_PATH = SETTINGS_PATH.with_name('question_generator_question_presets.json')


def generate_batch(settings):
    mapping = compile_table(table_rows(settings))
    fallback = mapping.pop('*')[1]
    result = generate_questions(int(settings['count']), fallback, settings['template'],
                                float(settings['probability']),
                                rng=make_rng(settings['random_mode'], settings['seed']),
                                balanced_targets=parse_targets(settings['balanced_targets'])
                                if settings['random_mode'] == '偽隨機' else (), symbol_domains=mapping)
    return [line for line in result.splitlines() if line.strip()]


def question_recipe(sources):
    """Group consecutive questions from the same original batch."""
    result = []
    previous = None
    for source in sources:
        if source is previous and result:
            result[-1]['count'] = str(int(result[-1]['count']) + 1)
        else:
            result.append(dict(source, count='1'))
        previous = source
    return result


def load_question_presets(path=None):
    path = QUESTION_PRESETS_PATH if path is None else Path(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError('出題 Preset 格式錯誤')
    for name, batches in data.items():
        if not isinstance(batches, list) or not batches:
            raise ValueError('出題 Preset 批次格式錯誤')
        for batch in batches:
            if not isinstance(batch, dict) or any(not isinstance(batch.get(k), str) for k in DEFAULT_SETTINGS):
                raise ValueError('出題 Preset 參數格式錯誤')
            if int(batch['count']) <= 0:
                raise ValueError('出題 Preset 題數錯誤')
    return data


def regenerate_recipe(recipe):
    questions, sources = [], []
    for batch in recipe:
        snapshot = dict(batch)
        generated = generate_batch(snapshot)
        questions.extend(generated)
        sources.extend([snapshot] * len(generated))
    return questions, sources


def question_generator():
    root = tk.Tk()
    root.title('數學題目生成器')
    root.geometry('1000x820')
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill='x')
    frame.columnconfigure(1, weight=1)
    remembered = load_settings()
    variables = {key: tk.StringVar(value=value)
                 for key, value in remembered.items()}
    count, domain, algebra, pool, template, probability, random_mode, seed, balanced_targets = (
        variables[key] for key in DEFAULT_SETTINGS if key != 'symbol_table'
    )
    fields = [('新增題數', count), ('式子模板（s 隨機 + 或 -）', template),
              ('標準化概率 [0,1]', probability)]
    for i, (label, var) in enumerate(fields):
        ttk.Label(frame, text=label).grid(row=i, column=0, sticky='w', pady=4)
        ttk.Entry(frame, textvariable=var).grid(row=i, column=1, sticky='ew', pady=4)
    table_var = variables['symbol_table']
    table_frame = ttk.LabelFrame(frame, text='佔位符管理（* 為未指定字母的預設數字集合）')
    table_frame.grid(row=3, column=0, columnspan=2, sticky='ew', pady=5)
    table_frame.columnconfigure(0, weight=1)
    tree = ttk.Treeview(table_frame, columns=('symbol', 'kind', 'domain'), show='headings', height=4)
    for col, label, width in [('symbol','佔位符',90),('kind','類型',100),('domain','抽樣集合',420)]:
        tree.heading(col, text=label)
        tree.column(col, width=width)
    tree.grid(row=0, column=0, sticky='ew')
    scroll = ttk.Scrollbar(table_frame, orient='vertical', command=tree.yview)
    scroll.grid(row=0, column=1, sticky='ns')
    tree.configure(yscrollcommand=scroll.set)
    def current_rows():
        return table_rows({k: v.get() for k,v in variables.items()})
    def refresh_table(*args):
        tree.delete(*tree.get_children())
        try:
            for symbol, (kind, spec) in current_rows().items():
                tree.insert('', 'end', iid=symbol, values=(symbol, '數字' if kind == 'number' else '代數', spec))
        except (ValueError, TypeError):
            pass
    def edit_row(edit=False):
        selected = tree.selection()
        if edit and not selected:
            return
        old = selected[0] if edit else None
        rows = current_rows()
        dialog = tk.Toplevel(root)
        dialog.title('編輯佔位符' if edit else '新增佔位符')
        dialog.transient(root)
        dialog.grab_set()
        sym = tk.StringVar(value=old or '')
        kind = tk.StringVar(value=rows[old][0] if old else 'number')
        spec = tk.StringVar(value=rows[old][1] if old else domain.get())
        ttk.Label(dialog,text='佔位符').grid(row=0,column=0,padx=8,pady=5)
        ttk.Entry(dialog,textvariable=sym,state='readonly' if old == '*' else 'normal').grid(row=0,column=1,padx=8)
        ttk.Label(dialog,text='類型').grid(row=1,column=0,padx=8,pady=5)
        ttk.Combobox(dialog,textvariable=kind,values=('number','algebra'),state='readonly').grid(row=1,column=1,padx=8)
        ttk.Label(dialog,text='集合（可自訂逗號分隔）').grid(row=2,column=0,padx=8,pady=5)
        chooser = ttk.Combobox(dialog,textvariable=spec,width=40)
        chooser.grid(row=2,column=1,padx=8)
        single_var = tk.StringVar()
        single_label = ttk.Label(dialog, text='固定數字')
        single_entry = ttk.Entry(dialog, textvariable=single_var, width=40)
        single_label.grid(row=3, column=0, padx=8, pady=5)
        single_entry.grid(row=3, column=1, padx=8)

        def update_single(*args):
            if kind.get() == 'number' and spec.get() == CUSTOM_SINGLE:
                single_label.grid()
                single_entry.grid()
            else:
                single_label.grid_remove()
                single_entry.grid_remove()

        def update_choices(*args):
            chooser.configure(values=list(DOMAINS) + [CUSTOM_SINGLE] if kind.get() == 'number' else ['x','x,y,z','x,x^2,x^{-1},1'])
            if kind.get() != 'number' and spec.get() == CUSTOM_SINGLE:
                spec.set('x')
            update_single()

        # Restore the single-number editor when editing a saved singleton.
        if kind.get() == 'number' and spec.get() not in DOMAINS:
            try:
                single_var.set(single_number_spec(spec.get()))
                spec.set(CUSTOM_SINGLE)
            except ValueError:
                pass
        kind.trace_add('write',update_choices)
        spec.trace_add('write',update_single)
        update_choices()
        def commit():
            try:
                key = sym.get().strip()
                new = dict(rows)
                if key != old and key in new:
                    raise ValueError('佔位符已存在')
                if old is not None:
                    del new[old]
                value = single_number_spec(single_var.get()) if kind.get() == 'number' and spec.get() == CUSTOM_SINGLE else spec.get().strip()
                new[key] = [kind.get(), value]
                compile_table(new)
                table_var.set(json.dumps(new,ensure_ascii=False))
                dialog.destroy()
            except (ValueError, KeyError, ZeroDivisionError) as e:
                messagebox.showerror('集合錯誤',str(e),parent=dialog)
        ttk.Button(dialog,text='確定',command=commit).grid(row=4,column=1,pady=8)
    def remove_row():
        selected = tree.selection()
        if not selected or selected[0] == '*':
            return
        rows = current_rows()
        del rows[selected[0]]
        table_var.set(json.dumps(rows,ensure_ascii=False))
    controls = ttk.Frame(table_frame)
    controls.grid(row=1,column=0,sticky='w')
    ttk.Button(controls,text='新增佔位符',command=edit_row).pack(side='left')
    ttk.Button(controls,text='編輯佔位符',command=lambda:edit_row(True)).pack(side='left')
    ttk.Button(controls,text='刪除佔位符',command=remove_row).pack(side='left')
    tree.bind('<Double-1>',lambda event:edit_row(True))
    table_var.trace_add('write',refresh_table)
    refresh_table()
    ttk.Label(frame, text='隨機模式').grid(row=6, column=0, sticky='w', pady=4)
    mode_bar = ttk.Frame(frame)
    mode_bar.grid(row=6, column=1, sticky='w')
    ttk.Radiobutton(mode_bar, text='真隨機', variable=random_mode,
                    value='真隨機').pack(side='left', padx=(0, 12))
    ttk.Radiobutton(mode_bar, text='偽隨機', variable=random_mode,
                    value='偽隨機').pack(side='left')
    ttk.Label(frame, text='Seed（選填）').grid(row=7, column=0, sticky='w', pady=4)
    seed_entry = ttk.Entry(frame, textvariable=seed)
    seed_entry.grid(row=7, column=1, sticky='ew', pady=4)

    ttk.Label(frame, text='均衡抽樣對象（例如 a,x,s）').grid(row=8, column=0, sticky='w', pady=4)
    target_entry = ttk.Entry(frame, textvariable=balanced_targets)
    target_entry.grid(row=8, column=1, sticky='ew', pady=4)

    def update_seed_state(*args):
        target_entry.configure(state='normal' if random_mode.get() == '偽隨機' else 'disabled')

    random_mode.trace_add('write', update_seed_state)
    update_seed_state()
    questions = []
    sources = []
    output_frame = ttk.Frame(root)
    output = tk.Listbox(output_frame, font=('Consolas', 12), selectmode=tk.EXTENDED, exportselection=False)
    vertical = ttk.Scrollbar(output_frame, orient='vertical', command=output.yview)
    horizontal = ttk.Scrollbar(output_frame, orient='horizontal', command=output.xview)
    output.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    output.grid(row=0, column=0, sticky='nsew')
    vertical.grid(row=0, column=1, sticky='ns')
    horizontal.grid(row=1, column=0, sticky='ew')
    output_frame.rowconfigure(0, weight=1)
    output_frame.columnconfigure(0, weight=1)
    status = tk.StringVar(value='目前題數：0')

    def refresh_questions():
        output.delete(0, tk.END)
        for i, question in enumerate(questions, 1):
            output.insert(tk.END, f'{i:03d}  {question}')
        status.set(f'目前題數：{len(questions)}')

    def question_text():
        return '\n'.join(questions)

    def delete_questions():
        indices = output.curselection()
        if not indices:
            messagebox.showwarning('提示', '請先選取要刪除的題目。')
            return
        for i in reversed(indices):
            del questions[i]
            del sources[i]
        refresh_questions()

    def clear_questions():
        if questions and messagebox.askyesno('清空題目區', '確定清空全部題目？', parent=root):
            questions.clear()
            sources.clear()
            refresh_questions()
    buttons = ttk.Frame(root)
    buttons.pack(fill='x', padx=12)
    def remember():
        try:
            save_settings({key: var.get() for key, var in variables.items()})
            return True
        except OSError as e:
            messagebox.showwarning('設定儲存失敗', str(e))
            return False

    # 被動記憶：輸入變更後延遲儲存，避免每次按鍵都寫入檔案。
    pending = None

    def autosave():
        nonlocal pending
        pending = None
        remember()

    def schedule_save(*args):
        nonlocal pending
        if pending is not None:
            root.after_cancel(pending)
        pending = root.after(500, autosave)

    for var in variables.values():
        var.trace_add('write', schedule_save)

    preset_bar = ttk.Frame(root, padding=(12, 0, 12, 8))
    preset_bar.pack(fill='x', before=buttons)
    ttk.Label(preset_bar, text='Preset').pack(side='left', padx=(0, 8))
    preset_var = tk.StringVar()
    preset_box = ttk.Combobox(preset_bar, textvariable=preset_var, state='readonly', width=30)
    preset_box.pack(side='left', padx=4)
    try:
        presets = load_presets()
        preset_ok = True
    except (OSError, ValueError) as e:
        presets = {}
        preset_ok = False
        messagebox.showwarning('Preset 讀取失敗', str(e))
    preset_box.configure(values=list(presets))

    def add_preset():
        if not preset_ok:
            messagebox.showerror('Preset 錯誤', '請先修復設定檔，避免覆寫原有資料。')
            return
        name = simpledialog.askstring('新增 Preset', '請輸入設定名稱：', parent=root)
        if not name or not name.strip():
            return
        name = name.strip()
        if name in presets and not messagebox.askyesno('覆寫 Preset', f'覆寫「{name}」？'):
            return
        updated = dict(presets)
        updated[name] = {key: var.get() for key, var in variables.items()}
        try:
            save_presets(updated)
        except OSError as e:
            messagebox.showerror('Preset 儲存失敗', str(e))
            return
        presets.clear()
        presets.update(updated)
        preset_box.configure(values=list(presets))
        preset_var.set(name)

    def delete_preset():
        if not preset_ok:
            messagebox.showerror('Preset 錯誤', '請先修復設定檔，避免覆寫原有資料。')
            return
        name = preset_var.get()
        if name not in presets:
            messagebox.showwarning('提示', '請先選擇要刪除的 Preset。')
            return
        if not messagebox.askyesno('刪除 Preset', f'確定刪除「{name}」？', parent=root):
            return
        updated = dict(presets)
        del updated[name]
        try:
            save_presets(updated)
        except OSError as e:
            messagebox.showerror('Preset 儲存失敗', str(e))
            return
        presets.clear()
        presets.update(updated)
        preset_box.configure(values=list(presets))
        preset_var.set('')

    def apply_preset(event=None):
        selected = presets.get(preset_var.get())
        if selected is None:
            return
        for key, value in selected.items():
            if key == 'domain' and value not in DOMAINS:
                value = DEFAULT_SETTINGS[key]
            if key == 'random_mode' and value not in ('真隨機', '偽隨機'):
                value = DEFAULT_SETTINGS[key]
            variables[key].set(value)
        remember()

    preset_box.bind('<<ComboboxSelected>>', apply_preset)
    ttk.Button(preset_bar, text='新增 Preset', command=add_preset).pack(side='left', padx=4)
    ttk.Button(preset_bar, text='載入 Preset', command=apply_preset).pack(side='left', padx=4)
    ttk.Button(preset_bar, text='刪除 Preset', command=delete_preset).pack(side='left', padx=4)

    def initialize():
        if not messagebox.askyesno('初始化 Preset', '恢復預設參數？已新增的題目將保留。'):
            return
        preset_var.set('')
        for key, value in DEFAULT_SETTINGS.items():
            variables[key].set(value)
        remember()

    ttk.Button(preset_bar, text='初始化 Preset', command=initialize).pack(side='left', padx=4)

    recipe_bar = ttk.Frame(root, padding=(12, 0, 12, 8))
    recipe_bar.pack(fill='x', before=buttons)
    ttk.Label(recipe_bar, text='出題 Preset').pack(side='left', padx=(0, 8))
    recipe_var = tk.StringVar()
    recipe_box = ttk.Combobox(recipe_bar, textvariable=recipe_var, state='readonly', width=26)
    recipe_box.pack(side='left', padx=4)
    try:
        recipes = load_question_presets()
        recipe_ok = True
    except (OSError, ValueError) as e:
        recipes = {}
        recipe_ok = False
        messagebox.showwarning('出題 Preset 讀取失敗', str(e))
    recipe_box.configure(values=list(recipes))

    def store_recipes(updated, selected=''):
        if not recipe_ok:
            messagebox.showerror('出題 Preset 錯誤', '請先修復設定檔，避免覆寫原有資料。')
            return
        try:
            save_presets(updated, QUESTION_PRESETS_PATH)
        except OSError as e:
            messagebox.showerror('儲存失敗', str(e))
            return
        recipes.clear()
        recipes.update(updated)
        recipe_box.configure(values=list(recipes))
        recipe_var.set(selected)

    def add_recipe():
        if not questions:
            messagebox.showwarning('提示', '題目區沒有題目。')
            return
        name = simpledialog.askstring('新增出題 Preset', '請輸入名稱：', parent=root)
        if not name or not name.strip():
            return
        name = name.strip()
        if name in recipes and not messagebox.askyesno('覆寫', f'覆寫「{name}」？', parent=root):
            return
        store_recipes(dict(recipes, **{name: question_recipe(sources)}), name)

    def apply_recipe():
        recipe = recipes.get(recipe_var.get())
        if recipe is None:
            return
        if questions and not messagebox.askyesno('載入出題 Preset', '重新生成並取代目前題目區？', parent=root):
            return
        try:
            new_questions, new_sources = regenerate_recipe(recipe)
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as e:
            messagebox.showerror('生成錯誤', str(e))
            return
        questions[:] = new_questions
        sources[:] = new_sources
        refresh_questions()

    def delete_recipe():
        name = recipe_var.get()
        if name in recipes and messagebox.askyesno('刪除出題 Preset', f'確定刪除「{name}」？', parent=root):
            updated = dict(recipes)
            del updated[name]
            store_recipes(updated)

    def show_recipe():
        recipe = recipes.get(recipe_var.get()) if recipe_var.get() else question_recipe(sources)
        if not recipe:
            return
        text = '\n'.join(f"{i}. {batch['template']}  × {batch['count']} 題" for i, batch in enumerate(recipe, 1))
        messagebox.showinfo('出題配置', text, parent=root)

    for label, command in [('新增出題 Preset', add_recipe), ('載入並出題', apply_recipe),
                           ('刪除', delete_recipe), ('查看配置', show_recipe)]:
        ttk.Button(recipe_bar, text=label, command=command).pack(side='left', padx=4)

    def on_close():
        if remember() or messagebox.askyesno('離開', '設定未儲存，仍要離開？'):
            root.destroy()

    def generate():
        try:
            snapshot = {key: var.get() for key, var in variables.items()}
            result = generate_batch(snapshot)
            questions.extend(result)
            sources.extend([snapshot] * len(result))
            refresh_questions()
            output.see(tk.END)
            remember()
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as e:
            messagebox.showerror('生成錯誤', str(e))
    def copy():
        root.clipboard_clear()
        root.clipboard_append(question_text())
    def save_pdf():
        text = question_text()
        if not text.strip():
            messagebox.showwarning('提示', '請先生成題目')
            return
        path = filedialog.asksaveasfilename(defaultextension='.pdf',
                                             filetypes=[('PDF', '*.pdf')],
                                             initialfile='questions.pdf')
        if not path:
            return
        try:
            export_pdf(text, path)
            messagebox.showinfo('完成', f'PDF 已儲存：\n{path}')
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            messagebox.showerror('PDF 輸出錯誤', str(e))
    def preview():
        text = question_text()
        if not text.strip():
            messagebox.showwarning('提示', '請先生成題目')
            return
        try:
            preview_pdf(text)
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            messagebox.showerror('PDF 預覽錯誤', str(e))
    ttk.Button(buttons, text='預覽結果', command=preview).pack(side='left', padx=4)
    ttk.Button(buttons, text='輸出 PDF', command=save_pdf).pack(side='left', padx=4)
    ttk.Button(buttons, text='新增題目', command=generate).pack(side='left', padx=4)
    ttk.Button(buttons, text='複製 LaTeX', command=copy).pack(side='left', padx=4)
    ttk.Button(buttons, text='刪除題目', command=delete_questions).pack(side='left', padx=4)
    ttk.Button(buttons, text='清空題目區', command=clear_questions).pack(side='left', padx=4)
    root.protocol('WM_DELETE_WINDOW', on_close)
    ttk.Label(root, textvariable=status).pack(anchor='w', padx=12, pady=(8,0))
    output_frame.pack(fill='both', expand=True, padx=12, pady=10)
    output.bind('<Delete>', lambda event: delete_questions())
    root.mainloop()

if __name__ == '__main__':
    question_generator()
