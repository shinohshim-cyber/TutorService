"""Bounded readiness query; engine creation is exposed for composition-root injection."""
from sqlalchemy import create_engine, text


class HealthRepository:
    def __init__(self, engine):
        self.engine = engine

    def check(self):
        with self.engine.connect() as connection:
            connection.execute(text('SELECT 1'))
