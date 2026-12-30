"""Pure functional regressions. Fixtures are never read by the catalogue builder."""
import json
from pathlib import Path
import unittest
from bs4 import BeautifulSoup as Soup
from admissions import (generic_html,tulsu_card,fa_stats,parse_pdf,tsput_pdf_grid,parse_grid,
                         html_grid,form_name,mosina_card,one_year,observation,amount)
from scraper import SOURCES, verified_url, finalize,reviewed
from fix_data import clean_payload
ROOT=Path(__file__).resolve().parents[1];FIX=Path(__file__).parent/'fixtures'
TU='https://tulsu.ru/programs/31.05.01'
FA='https://www.fa.ru/tula/for-applicants/priyemka/statistika-priema/'
def soup(x):return Soup(x,'html.parser')
class ParserTests(unittest.TestCase):
 def test_real_tulsu_blank_score_vs_ege(self):
    names,obs=tulsu_card(soup((FIX/'tulsu-31.05.01.html').read_text()),TU,2026)
    self.assertEqual(set(names),{'31.05.01'});self.assertEqual({z['field']:z['value'] for z in obs},{'budgetSeats':139,'paidSeats':161,'tuitionPerYear':245000})
    self.assertTrue(all(z['form']=='Очная' and z['year']==2026 and z['url']==TU for z in obs))
    self.assertFalse(tulsu_card(soup((FIX/'tulsu-31.05.01.html').read_text()),TU,2027)[1])
    self.assertFalse(tulsu_card(soup((FIX/'tulsu-31.05.01.html').read_text()),TU.replace('31.05.01','31.05.02'),2026)[1])
 def test_mosina_official_gpa(self):
    u='https://abitur71.tsu.tula.ru/college-programmes/additivnye-tehnologii'
    n,o=mosina_card(soup((FIX/'mosina-15.02.09.html').read_text()),u,2026)
    self.assertEqual(n,{'15.02.09':'Аддитивные технологии'})
    self.assertEqual({z['field']:z['value'] for z in o},{'budgetSeats':25,'paidSeats':5,'tuitionPerYear':110000,'minGpaBudget':4.3})
    self.assertTrue(all(z['form']=='Очная' and z['base']=='После 9 класса' for z in o))
    self.assertEqual(next(z['year'] for z in o if z['field']=='minGpaBudget'),2025)
 def test_real_fa_tabs_forms_masters_averages(self):
    f=soup((FIX/'fa-statistics.html').read_text());n,o=fa_stats(f,FA,2026)
    self.assertEqual({v['value'] for v in o if v['code']=='38.03.01' and v['form']=='Очная'},{242})
    self.assertEqual({v['value'] for v in fa_stats(f,FA,2025)[1] if v['code']=='38.03.01' and v['form']=='Очная'},{254})
    self.assertNotIn(136,[x['value']for x in o]);self.assertTrue(all(x['year']==2025 and x['field']=='minScoreBudget' for x in o))
 def test_years_and_forms(self):
    self.assertEqual(one_year('2026/27'),2026);self.assertIsNone(one_year('за 2025 и 2026 год'));self.assertIsNone(one_year('2024-2026'));self.assertIsNone(one_year('Статистика 2025–2026'));self.assertEqual(one_year('2026-2027 учебный год'),2026)
    self.assertEqual(form_name('Очное'), 'Очная');self.assertEqual(form_name('очно-заочная с применением ДОТ'),'Очно-заочная с ДОТ');self.assertFalse(form_name('очная / заочная'))
 def test_vacancies_thresholds_average_quotas(self):
    src='https://example.org/sveden/vacant/';h='<h2>План приема 2026</h2><table><tr><th>Код</th><th>Наименование специальности</th><th>Форма обучения</th><th>Бюджетные места</th></tr><tr><td>09.02.07</td><td>Название программы</td><td>Очная</td><td>19</td></tr></table>'
    n,o=generic_html(soup(h),src,2026);self.assertIn('09.02.07',n);self.assertEqual(o,[])
    for extra in ['Средний балл ЕГЭ на бюджет','Минимальный балл вступительного испытания','Бюджетные места в пределах особой квоты']:
        rows=[['Код','Форма обучения',extra],['09.03.01','Очная','91']]
        self.assertFalse(parse_grid(rows,'Результаты приема 2025',FA,2026)[1])
 def test_rows_columns_year_and_funding(self):
    h='<table><tr><th rowspan="2">Код</th><th rowspan="2">Форма обучения</th><th colspan="2">Проходной балл на бюджет</th></tr><tr><th>2024</th><th>2025</th></tr><tr><td rowspan="2">09.03.01</td><td>Очная</td><td>221</td><td>230</td></tr><tr><td>Заочная</td><td>180</td><td>185</td></tr></table>'
    n,o=parse_grid(html_grid(soup(h).table),'Статистика 2024 и 2025',FA,2026)
    self.assertEqual({(x['form'],x['value']) for x in o},{('Очная',230),('Заочная',185)})
 def test_tuition_units(self):
    header=['Код','Форма обучения','Стоимость за весь срок, руб.'];d=['09.03.01','Очная','420 000']
    self.assertFalse(parse_grid([header,d],'Стоимость обучения 2026',FA,2026)[1])
    header[-1]='Стоимость в год, руб.';self.assertEqual(parse_grid([header,d],'Стоимость обучения 2026',FA,2026)[1][0]['value'],420000)
    self.assertIsNone(amount('15–30','paidSeats'));self.assertEqual(amount('0','budgetSeats'),0);self.assertIsNone(amount('—','paidSeats'))
 def test_spo_gpa_not_ege(self):
    rows=[['Код','Форма обучения','Проходной балл аттестата (бюджет)'],['09.02.07','Очная','4,375']]
    o=parse_grid(rows,'Результаты 2025',FA,2026)[1];self.assertEqual([(v['field'],v['value']) for v in o],[('minGpaBudget',4.375)])
 def test_pdf_real_reader_and_damaged(self):
    b=(FIX/'synthetic-table.pdf').read_bytes();n,o,_=parse_pdf(b,'https://example.org/plan.pdf',2026)
    self.assertEqual({(x['form'],x['field'],x['value']) for x in o},{('Очная','budgetSeats',13),('Очная','paidSeats',0),('Заочная','budgetSeats',5),('Заочная','paidSeats',7)})
    self.assertTrue(all(x['page']==1 for x in o));self.assertEqual(parse_pdf(b'not a pdf',FA,2026)[1],[])
 def test_tsp_nested_B_K(self):
    g=[['Код ФГОС','Направление','Профиль','Бакалавриат','','','','',''],['','','','Всего','','Очная форма','','Заочная форма',''],['','','','Б','К','Б','К','Б','К'],['09.03.03','Прикладная информатика','Профиль тестовый','20','25','20','15','-','10']]
    n,o=tsput_pdf_grid(g,'Количество мест для приема на 2026/27 учебный год',TU,2026,2)
    self.assertEqual({(x['form'],x['value']) for x in o},{('Очная',20),('Очная',15),('Заочная',10)})
 def test_clean_zero_null_links_and_exact_gpa(self):
    p={'code':'09.02.07','title':'Тестовая программа','shortInst':'Т','sourceUrl':FA,'scoresUrl':FA+'?a=1&b=2','officialSite':'https://www.fa.ru/tula/','budgetSeats':None,'paidSeats':0,'tuitionPerYear':43001,'minGpaBudget':4.375,'variants':[{'facts':{'x':{'year':2025}}}]}
    c=clean_payload({'programs':[p]})['programs'][0]
    for k in ['sourceUrl','scoresUrl','officialSite','budgetSeats','paidSeats','tuitionPerYear','minGpaBudget','variants']:self.assertEqual(c[k],p[k])
 def test_conflicts_not_summed(self):
    s=SOURCES[0];base={'shortInst':s['shortInst'],'code':'31.05.01'}
    o=[observation('31.05.01','budgetSeats',i,2026,'Очная',TU,'План') for i in [10,30]]
    p=finalize(base,o,s,TU,None,'ok',2026,'2026-12-27')
    self.assertIsNone(p['budgetSeats']);self.assertTrue(p['conflicts'])
 def test_rejected_domains_and_wrong_campaign(self):
    s=next(x for x in SOURCES if x['shortInst']=='ТФ Финуниверситета')
    for url in ['javascript:alert(1)','https://www.fa.ru.evil.example/tula/','https://www.fa.ru/for-applicants/','https://www.fa.ru@other.example/tula/']:self.assertFalse(verified_url(s,url))
    self.assertTrue(verified_url(s,FA))
    src=next(x for x in SOURCES if x['shortInst']=='ДПК')
    self.assertEqual(reviewed(src,2027),({},[]));self.assertEqual(reviewed(src,2026,False),({},[]))
    self.assertEqual({(x['form'],x['value']) for x in reviewed(src,2026)[1] if x['code']=='13.02.13'},{('Очная',30),('Очно-заочная',25)})
if __name__=='__main__':unittest.main()
