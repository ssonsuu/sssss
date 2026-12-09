"""Expanded-expression generator. Place beside question_generator_v18.py.
Requires sympy: python -m pip install sympy
"""
import json
import re
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
from pathlib import Path
from fractions import Fraction
import sympy as sp
import question_generator_v18 as base

SETTINGS_PATH = base.BASE_DIR / 'expansion_generator_settings.json'
DEFAULT_SETTINGS = dict(base.DEFAULT_SETTINGS, template='s(ax+ay)(ax+ay)',
    count='20', probability='1', symbol_table=json.dumps({
        '*': ['number', '非零整數 [-5,5]'],
        'x': ['algebra', 'x'], 'y': ['algebra', 'y']}, ensure_ascii=False))


def to_sympy(node):
    k = node.kind
    if k == 'num':
        v = Fraction(node.value)
        return sp.Rational(v.numerator, v.denominator)
    if k in ('alg', 'var'):
        m = re.fullmatch(r'([A-Za-z])(?:\^\{([-+]?\d+)\})?', node.value)
        if not m:
            raise ValueError('不支援的代數元素：' + node.value)
        return sp.Symbol(m[1]) ** int(m[2] or 1)
    if k in ('group', 'brace'):
        return to_sympy(node.left)
    if k == 'unary':
        v = to_sympy(node.left)
        return -v if node.value == '-' else v
    a, b = to_sympy(node.left), to_sympy(node.right)
    if k == 'power':
        if not b.is_Integer or abs(b) > 30:
            raise ValueError('展開僅支援絕對值不超過 30 的整數指數')
        if a == 0 and b <= 0:
            raise ValueError('零的非正次方未定義')
        return a ** b
    if k == 'frac' or node.value in ('/', r'\div'):
        if b == 0:
            raise ValueError('分母不可為零')
        return a / b
    if k == 'bin':
        if node.value == '+': return a + b
        if node.value == '-': return a - b
        if node.value in ('implicit', '*', r'\cdot', r'\times'): return a * b
    raise ValueError('不支援的運算')


def generate(settings):
    count = int(settings['count'])
    if not 1 <= count <= 10000:
        raise ValueError('題數須介於 1 與 10000')
    p = float(settings['probability'])
    if not 0 <= p <= 1: raise ValueError('標準化概率須介於 0 與 1')
    mapping = base.compile_table(base.table_rows(settings))
    fallback = mapping.pop('*')[1]
    rng = base.make_rng(settings['random_mode'], settings['seed'])
    targets = base.parse_targets(settings['balanced_targets']) if settings['random_mode'] == '偽隨機' else ()
    result = []
    for _ in range(count):
        node = base.Parser(settings['template'], fallback, rng=rng,
                           balanced_targets=targets, symbol_domains=mapping).parse()
        value = sp.expand(to_sympy(node))
        if value.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
            raise ValueError('生成了未定義的式子')
        original = base.normalize_expression(node, p, rng)
        expanded = sp.latex(value, order='lex')
        result.append((original, expanded))
    return result


def load_settings():
    settings = DEFAULT_SETTINGS.copy()
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding='utf-8'))
        for key in settings:
            if isinstance(data.get(key), str): settings[key] = data[key]
        base.compile_table(base.table_rows(settings))
    except (OSError, ValueError, TypeError, AttributeError):
        return DEFAULT_SETTINGS.copy()
    return settings


def main():
    root = tk.Tk()
    root.title('展開式生成器')
    root.geometry('900x620')
    remembered = load_settings()
    vars = {k: tk.StringVar(value=v) for k,v in remembered.items()}
    top = ttk.Frame(root, padding=10); top.pack(fill='x'); top.columnconfigure(1, weight=1)
    for i, (label, key) in enumerate([('式子模板','template'),('題數','count')]):
        ttk.Label(top,text=label).grid(row=i,column=0,sticky='w',padx=5,pady=5)
        ttk.Entry(top,textvariable=vars[key]).grid(row=i,column=1,sticky='ew')
    output = ScrolledText(root, font=('Consolas',12), wrap='none')
    results = []
    mode = tk.StringVar(value='展開式')
    status = tk.StringVar(value='尚未生成')
    def snapshot(): return {k:v.get() for k,v in vars.items()}
    def persist():
        base.save_settings(snapshot(), SETTINGS_PATH)
    def render(*_):
        output.delete('1.0','end')
        output.insert('1.0','\n'.join('$$'+(b if mode.get()=='展開式' else a if mode.get()=='原式' else a+'='+b)+'$$' for a,b in results))
    def run():
        try:
            new = generate(snapshot()); results[:] = new; render(); persist()
            status.set(f'已生成 {len(results)} 題')
        except Exception as e: messagebox.showerror('生成錯誤',str(e),parent=root)
    def copy():
        root.clipboard_clear(); root.clipboard_append(output.get('1.0','end-1c'))
    def pdf(preview=False):
        try:
            text = output.get('1.0','end-1c')
            if not text.strip(): raise ValueError('請先生成題目')
            if preview: base.preview_pdf(text)
            else:
                path = base.filedialog.asksaveasfilename(parent=root,defaultextension='.pdf',filetypes=[('PDF','*.pdf')])
                if path: base.export_pdf(text,path)
        except Exception as e: messagebox.showerror('PDF 錯誤',str(e),parent=root)
    def settings_dialog():
        win = tk.Toplevel(root); win.title('生成參數'); win.transient(root); win.grab_set()
        local = {k:tk.StringVar(value=v.get()) for k,v in vars.items()}
        rows = base.table_rows(snapshot())
        tree = ttk.Treeview(win,columns=('symbol','kind','spec'),show='headings',height=6)
        for c,l,w in [('symbol','佔位符',80),('kind','類型',100),('spec','集合',330)]:
            tree.heading(c,text=l); tree.column(c,width=w)
        tree.pack(fill='x',padx=10,pady=8)
        def refresh():
            tree.delete(*tree.get_children())
            for k,(t,s) in rows.items(): tree.insert('','end',iid=k,values=(k,t,s))
        refresh()
        editor = ttk.Frame(win); editor.pack(fill='x',padx=10)
        sym,kind,spec = tk.StringVar(),tk.StringVar(value='number'),tk.StringVar(value=base.DEFAULT_SETTINGS['domain'])
        ttk.Entry(editor,textvariable=sym,width=7).pack(side='left')
        ttk.Combobox(editor,textvariable=kind,values=['number','algebra'],state='readonly',width=10).pack(side='left')
        combo=ttk.Combobox(editor,textvariable=spec,width=32); combo.pack(side='left',fill='x',expand=True)
        def choices(*_): combo.configure(values=list(base.DOMAINS)+['0','1/2'] if kind.get()=='number' else ['x','y','x,y','x,x^2,x^{-1},1'])
        kind.trace_add('write',choices); choices()
        def select(_=None):
            sel=tree.selection()
            if sel: sym.set(sel[0]); kind.set(rows[sel[0]][0]); spec.set(rows[sel[0]][1])
        tree.bind('<<TreeviewSelect>>',select)
        def upsert():
            try:
                candidate=dict(rows); candidate[sym.get().strip()]=[kind.get(),spec.get().strip()]
                base.compile_table(candidate); rows.clear(); rows.update(candidate); refresh()
            except Exception as e: messagebox.showerror('集合錯誤',str(e),parent=win)
        def remove():
            for k in tree.selection():
                if k!='*': rows.pop(k,None)
            refresh()
        ttk.Button(editor,text='新增／更新',command=upsert).pack(side='left')
        ttk.Button(win,text='刪除選取列',command=remove).pack(anchor='w',padx=10)
        fields=ttk.Frame(win,padding=10); fields.pack(fill='x')
        for i,(label,key) in enumerate([('隨機模式','random_mode'),('Seed（選填）','seed'),('均衡對象','balanced_targets'),('原式標準化概率','probability')]):
            ttk.Label(fields,text=label).grid(row=i,column=0,sticky='w')
            widget=ttk.Combobox(fields,textvariable=local[key],values=['真隨機','偽隨機'],state='readonly') if key=='random_mode' else ttk.Entry(fields,textvariable=local[key])
            widget.grid(row=i,column=1,sticky='ew',pady=3)
        def save():
            try:
                base.compile_table(rows); base.parse_targets(local['balanced_targets'].get()); base.make_rng(local['random_mode'].get(),local['seed'].get())
                if not 0<=float(local['probability'].get())<=1: raise ValueError('概率須介於 0 與 1')
                for key in ('random_mode','seed','balanced_targets','probability'): vars[key].set(local[key].get())
                vars['symbol_table'].set(json.dumps(rows,ensure_ascii=False)); persist(); win.destroy()
            except Exception as e: messagebox.showerror('設定錯誤',str(e),parent=win)
        ttk.Button(win,text='儲存設定',command=save).pack(pady=8)
    bar=ttk.Frame(root,padding=10); bar.pack(fill='x')
    for label, fn in [('生成',run),('參數設定',settings_dialog),('複製 LaTeX',copy),('預覽 PDF',lambda:pdf(True)),('輸出 PDF',pdf)]:
        ttk.Button(bar,text=label,command=fn).pack(side='left',padx=3)
    ttk.Combobox(bar,textvariable=mode,values=['展開式','原式','原式＝展開式'],state='readonly',width=16).pack(side='right')
    mode.trace_add('write',render)
    output.pack(fill='both',expand=True,padx=10,pady=5)
    ttk.Label(root,textvariable=status).pack(anchor='w',padx=10,pady=5)
    def close():
        try: persist()
        except Exception as e: messagebox.showerror('儲存錯誤',str(e),parent=root); return
        root.destroy()
    root.protocol('WM_DELETE_WINDOW',close); root.mainloop()

if __name__=='__main__': main()
