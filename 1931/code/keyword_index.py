"""List PDF pages mentioning each keyword. Run after extract_1931.sh. Usage: python3 1931/code/keyword_index.py"""
import glob
kw=['leprosy','leper','blind','deaf','insan','infirm','goitre','Simla','Kangra','Kulu','Hill States','plague','influenza','malaria','epidemic','dispensar','hospital','Chamar','Lohar','Chamba','Mandi','Kasauli']
pages={int(f[-7:-4]):open(f).read().lower() for f in glob.glob('/tmp/c31/pages/*.txt')}
for k in kw:
    pg=sorted(n for n,t in pages.items() if k.lower() in t)
    print(f'{k}: {len(pg)} pages', pg[:30])
