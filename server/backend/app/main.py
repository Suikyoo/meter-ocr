"""FastAPI app: API, MQTT ingest lifecycle, and the built SPA."""
import logging
import os
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime

import numpy as np
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import api, db
from .classify import Classifier
from .detect import Detector
from .ingest import MqttIngest
from .zones import run_detection
from .settings import Settings, load_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

_AUTO = object()


def load_detector(path: str | None) -> Detector | None:
    if not path:
        return None
    try:
        detector = Detector(path)
        detector.detect(np.zeros((64, 64, 3), np.uint8))  # a model that cannot run is not loaded
        return detector
    except Exception:
        log.exception("cannot load detector model %s; zone detection is off", path)
        return None


def load_classifier(path: str | None) -> Classifier | None:
    if not path:
        return None
    try:
        classifier = Classifier(path)
        classifier.classify(np.zeros((64, 64), np.uint8), [(0, 0, 8, 16)])
        return classifier
    except Exception:
        log.exception("cannot load digit classifier %s; zone values are off", path)
        return None


def create_app(settings: Settings, start_mqtt: bool = True,
               clock: Callable[[], datetime] | None = None, detector=_AUTO,
               classifier=_AUTO) -> FastAPI:
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="detect")
    detector = load_detector(settings.detector_model) if detector is _AUTO else detector
    classifier = load_classifier(settings.classifier_model) if classifier is _AUTO else classifier

    def detect_job(device_id: str) -> None:
        conn = db.connect(settings.db_path)
        try:
            run_detection(conn, detector, settings.image_dir, device_id, int(time.time()))
        except Exception:
            log.exception("zone detection failed for %s", device_id)
        finally:
            conn.close()

    def on_image(device_id: str) -> None:
        if detector is not None:
            executor.submit(detect_job, device_id)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.connect(settings.db_path).close()  # create the schema before any request
        ingest = None
        if start_mqtt:
            ingest = MqttIngest(settings.mqtt_url, settings.mqtt_prefix, settings.db_path,
                                settings.image_dir, on_image, settings.archive_dir)
            ingest.start()
        yield
        if ingest:
            ingest.stop()
        executor.shutdown(wait=True)

    app = FastAPI(title="Meter server", lifespan=lifespan)
    app.state.settings = settings
    app.state.clock = clock or (lambda: datetime.now(settings.tz))
    app.state.detector = detector
    app.state.classifier = classifier
    app.state.executor = executor
    app.state.on_image = on_image
    app.include_router(api.router, prefix="/api")
    if settings.static_dir and os.path.isdir(settings.static_dir):
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="static")
    return app


app = create_app(load_settings())
