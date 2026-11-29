import sqlite3

import numpy as np

from eval.evidencias import emparejar, leer_ejecuciones, proyectar


def test_emparejar_exige_orden_y_duracion():
    ejecuciones = [{"id": i, "segundos": s} for i, s in enumerate((9.0, 1.0, 5.0, 40.0))]
    pruebas = [{"segundos": 1.2}, {"segundos": 5.5}]
    assert [e["id"] for _, e in emparejar(ejecuciones, pruebas)] == [1, 2]
    assert emparejar(ejecuciones, [{"segundos": 100.0}]) == []


def test_leer_ejecuciones_calcula_la_duracion(tmp_path):
    base = tmp_path / "n8n.sqlite"
    with sqlite3.connect(base) as c:
        c.execute(
            "create table execution_entity (id, workflowId, status, mode, startedAt, stoppedAt)"
        )
        for workflow in ("asistenteweb0001", "otro"):
            c.execute(
                "insert into execution_entity values (1, ?, 'success', 'webhook', ?, ?)",
                (workflow, "2026-11-29 10:00:00.000", "2026-11-29 10:00:02.500"),
            )
    assert [e["segundos"] for e in leer_ejecuciones(base)] == [2.5]


def test_proyectar_a_dos_dimensiones():
    puntos, consultas, varianza = proyectar(np.eye(4), np.eye(4)[:1])
    assert puntos.shape == (4, 2) and consultas.shape == (1, 2)
    assert 0 < varianza <= 1
