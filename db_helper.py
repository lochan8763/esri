from tinydb import TinyDB, Query
import constants

_tinydb = TinyDB("sync_db.json")  # Your TinyDB file


def save_server_gen(layer_name: str, server_gen: int):
    query = Query()
    table = _tinydb.table(constants.SERVERGEN_TABLE)

    # Update if exists, else insert
    if table.contains(query.layer == layer_name):
        table.update({"server_gen": server_gen}, query.layer == layer_name)
    else:
        table.insert({"layer": layer_name, "server_gen": server_gen})


def save_full_sync_data(layer_name: str, records: list):
    data_table = _tinydb.table(constants.DATA_TABLE)

    # Step 2: Insert new full sync records
    for record in records:
        data_table.insert({"layer": layer_name, "data": record})
