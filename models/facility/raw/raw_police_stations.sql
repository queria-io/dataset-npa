{# 警察庁 全国警察施設名称位置等の警察署の一覧。main.py が Excel から .queria/npa_police_stations.csv に、値を変えずに保存する。 #}

select *
from read_csv('.queria/npa_police_stations.csv', header=true, all_varchar=true)
