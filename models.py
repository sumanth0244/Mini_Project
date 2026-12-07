import mysql.connector
from config import Config

def create_patient(patient_code, full_name, email=None, age=None, caregiver_name=None, game_keys=()):
    """Create a patient and initialise their activity levels atomically."""
    c = conn()
    q = c.cursor()
    try:
        q.execute(
            'INSERT INTO patients(patient_code,full_name,email,age,caregiver_name) VALUES(%s,%s,%s,%s,%s)',
            (patient_code, full_name, email, age, caregiver_name),
        )
        patient_id = q.lastrowid
        for game_key in game_keys:
            q.execute(
                'INSERT INTO patient_game_levels(patient_id,game_id) SELECT %s,id FROM games WHERE game_key=%s',
                (patient_id, game_key),
            )
            if q.rowcount != 1:
                raise RuntimeError(f'Game setup missing for activity: {game_key}')
        c.commit()
        return patient_id
    except Exception:
        c.rollback()
        raise
    finally:
        q.close()
        c.close()

def conn(): return mysql.connector.connect(**Config.DB)
def one(sql,args=()):
    c=conn(); q=c.cursor(dictionary=True)
    try: q.execute(sql,args); return q.fetchone()
    finally: q.close(); c.close()
def all(sql,args=()):
    c=conn(); q=c.cursor(dictionary=True)
    try: q.execute(sql,args); return q.fetchall()
    finally: q.close(); c.close()
def run(sql,args=()):
    c=conn(); q=c.cursor()
    try: q.execute(sql,args); c.commit(); return q.lastrowid
    finally: q.close(); c.close()
