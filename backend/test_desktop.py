from pathlib import Path
import sqlite3
import tempfile
import unittest

from backend.test_client import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.main import create_app
from backend.analysis import Review, VERSION
from backend.archive import Game
from desktop.transfer import copy_database


class DesktopTests(unittest.TestCase):
    def test_transfer_and_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / 'source.db'
            with TestClient(create_app(source)) as c:
                c.put('/api/profile', json={'username':'Player'}).raise_for_status()
                db = create_engine('sqlite:///' + str(source))
                with Session(db) as s, s.begin():
                    for i in range(22):
                        opponent = {'username': 'A_B' if i == 0 else 'AxB'}
                        me = {'username': 'player'}
                        white, black = (me, opponent) if i % 2 else (opponent, me)
                        s.add(Game(owner='player', url=str(i), ended=i, result='Win',
                                   payload=dict(white=white, black=black,
                                                time_class='rapid' if i == 0 else 'bullet')))
                    s.add(Review(owner='player', url='0', report=dict(
                        version=VERSION, accuracy={'white':70,'black':90})))
                db.dispose()
                self.assertEqual(c.get('/api/games?reviewed=false').json()['matched'], 21)
                self.assertEqual(c.get('/api/games?opponent=a_b').json()['matched'], 1)
                query = '/api/games?opponent=a_b&result=Win&mode=rapid&reviewed=true'
                data = c.get(query).json()
                self.assertEqual(data['total'],22)
                self.assertEqual(data['games'][0]['accuracy'],90)
                self.assertEqual(c.get('/api/games?result=Loss').json()['matched'],0)
                snap = folder / 'backup.tempo'
                self.assertEqual(copy_database(source,snap)['games'],22)
            target = folder / 'restore.db'
            copy_database(snap,target)
            with self.assertRaises(FileExistsError):
                copy_database(snap,target)
            with TestClient(create_app(target)) as c:
                self.assertEqual(c.get(query).json(),data)
            bad = folder / 'bad.db'
            sqlite3.connect(bad).close()
            with self.assertRaises(ValueError):
                copy_database(bad,folder / 'bad.tempo')
