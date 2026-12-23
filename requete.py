"""Interroge la base propre et le brut attaché : python requete.py "SELECT ..." """

import sys 

import pandas as pd
from pipeline.store import connect

pd.set_option("display.width",160)
pd.set_option("display.max_columns",12)
con=connect()
print(con.execute(sys.argv[1]).fetchdf().to_string(index=False))

