"""警察署と交番・駐在所の所在地を geocoder で座標と市区町村コードにする。所在地ごとに 1 行。"""

import geocode


def model(dbt, session):
    dbt.config(materialized="table")
    rows = dbt.ref("int_facility_address").order("address").fetchall()
    return geocode.geocode([address for (address,) in rows])
