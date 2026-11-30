from src.engine import build,docs
if __name__=='__main__':
    build(True)
    for d in docs(): print(d['company'],d['pages'],d['usable'],d['chunks'])
