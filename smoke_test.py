import question_generator_v18 as q
import expansion_generator as e
import sympy as sp

settings = dict(q.DEFAULT_SETTINGS, count='21', seed='42', random_mode='偽隨機')
items = q.generate_batch(settings)
assert len(items) == 21 and items == q.generate_batch(settings)
assert all(s.startswith('$$') and s.endswith('$$') for s in items)
assert q.latex_document('\n'.join(items)).count(r'\newpage') == 1
settings = dict(e.DEFAULT_SETTINGS, count='20', seed='42', random_mode='偽隨機')
assert len(e.generate(settings)) == 20 and e.generate(settings) == e.generate(settings)
x, y = sp.symbols('x y')
node = q.Parser('(x+y)(x-y)', [1], symbol_domains={'x':('algebra',['x']), 'y':('algebra',['y'])}).parse()
assert sp.expand(e.to_sympy(node)) == x*x-y*y
print('Smoke tests passed.')
