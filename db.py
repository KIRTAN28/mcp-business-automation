import sqlite3

conn = sqlite3.connect("processed_msg.db")
cursor = conn.cursor()
cursor.execute("""

CREATE TABLE IF NOT EXISTS processed_msg(msg_text TEXT PRIMARY KEY)
""")

conn.commit()

def is_msg_exist(msg):
    cursor.execute("SELECT msg_text FROM processed_msg WHERE msg_text =?",(msg,) )
    return cursor.fetchone() is not None

def save_msg(msg):
    cursor.execute("INSERT OR IGNORE INTO processed_msg (msg_text) VALUES (?)  ",(msg,))
    conn.commit()
