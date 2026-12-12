from sqlalchemy import select, update

from app.database.models import Event, Job, Memory, Migration, now


class Store:
    def __init__(self, sessions):
        self.sessions = sessions

    def get(self, model, key):
        with self.sessions() as session:
            result = session.get(model, key)
            if result is None:
                raise LookupError(f"{model.__name__} not found")
            return result

    def add(self, instance):
        with self.sessions.begin() as session:
            session.add(instance)
            session.flush()
        return instance

    def list(self, model, limit=50, offset=0):
        with self.sessions() as session:
            return list(
                session.scalars(select(model).order_by(model.created_at.desc()).limit(limit).offset(offset))
            )

    def save_state(self, migration_id, state, status=None):
        with self.sessions.begin() as session:
            migration = session.get(Migration, migration_id)
            migration.state = dict(state)
            if status and (
                migration.status not in {"pause_requested", "cancel_requested"}
                or status in {"paused", "cancelled"}
            ):
                migration.status = status

    def set_status(self, migration_id, status):
        with self.sessions.begin() as session:
            migration = session.get(Migration, migration_id)
            if status != "running" or migration.status not in {
                "pause_requested",
                "cancel_requested",
                "cancelled",
            }:
                migration.status = status

    def event(self, migration_id, agent, kind, payload):
        return self.add(Event(migration_id=migration_id, agent=agent, kind=kind, payload=payload))

    def events(self, migration_id, after=0, limit=200):
        with self.sessions() as session:
            return list(
                session.scalars(
                    select(Event)
                    .where(Event.migration_id == migration_id, Event.id > after)
                    .order_by(Event.id)
                    .limit(limit)
                )
            )

    def remember(self, migration_id, agent, data):
        self.add(Memory(migration_id=migration_id, agent=agent, data=data))

    def recall(self, migration_id, agent):
        with self.sessions() as session:
            return list(
                reversed(
                    [
                        item.data
                        for item in session.scalars(
                            select(Memory)
                            .where(Memory.migration_id == migration_id, Memory.agent == agent)
                            .order_by(Memory.created_at.desc())
                            .limit(30)
                        )
                    ]
                )
            )

    def enqueue(self, migration_id, action, payload=None, allowed_statuses=None):
        with self.sessions.begin() as session:
            if allowed_statuses is not None:
                changed = session.execute(
                    update(Migration)
                    .where(Migration.id == migration_id, Migration.status.in_(allowed_statuses))
                    .values(status="queued")
                )
                if changed.rowcount != 1:
                    raise ValueError("Migration state changed; refresh before submitting again")
            pending = session.scalar(
                select(Job).where(Job.migration_id == migration_id, Job.status.in_(["queued", "running"]))
            )
            if pending:
                raise ValueError("A job is already queued or running")
            job = Job(migration_id=migration_id, action=action, payload=payload or {})
            session.add(job)
        return job

    def claim(self):
        with self.sessions.begin() as session:
            # CAS ensures that two workers cannot claim the same row, including SQLite.
            job = session.scalar(select(Job).where(Job.status == "queued").order_by(Job.created_at).limit(1))
            if job is None:
                return None
            result = session.execute(
                update(Job)
                .where(Job.id == job.id, Job.status == "queued")
                .values(status="running", started_at=now(), heartbeat_at=now())
            )
            if result.rowcount != 1:
                return None
            session.refresh(job)
            return job

    def finish_job(self, job_id, status):
        with self.sessions.begin() as session:
            session.get(Job, job_id).status = status
