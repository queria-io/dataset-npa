{# 警察庁 全国警察施設名称位置等の交番・駐在所の一覧。main.py が Excel から .queria/npa_police_boxes.csv に、値を変えずに保存する。 #}

select *
from read_csv('.queria/npa_police_boxes.csv', header=true, all_varchar=true)
