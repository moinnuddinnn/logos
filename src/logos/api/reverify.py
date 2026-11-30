"""Independently recheck archived LOGOS certificates."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from logos.api.jobs import invoke
from logos.api.problem import Problem
from logos.logic.render import certificate_renderings
from logos.storage.history import HistoryConflict, artifact_digest
from logos.workspace.session import Session


def reverify(attempt):

    result = attempt['result']

    eligible = (
        attempt['status'] == 'PROVED'
        and attempt['historical_verified']
    ) or attempt['status'] == 'IMPORTED'

    if not eligible or result.get('certificate') is None:
        raise HistoryConflict(
            'No archived LOGOS certificate is available for reverification'
        )

    if artifact_digest(result) != attempt['artifact_sha256']:
        raise HistoryConflict(
            'Archived certificate fingerprint mismatch'
        )

    problem = Problem.model_validate(
        attempt['problem']
    ).model_dump()

    if problem['mode'] == 'mathlib':
        raise HistoryConflict(
            'Mathlib source requires a separate Lean verification workflow'
        )

    session = Session(
        mode=problem['mode'],
        goal=problem['goal'],
        premises=problem['premises'],
        strategy=problem['strategy']
    )

    certificate = result['certificate']

    encoded = json.dumps(
        certificate,
        ensure_ascii=False,
        separators=(',', ':')
    ).encode('utf-8')

    if len(encoded) > 4_000_000:
        raise HistoryConflict(
            'Archived certificate exceeds verification limits'
        )

    with TemporaryDirectory(prefix='logos-history-') as directory:

        path = Path(directory) / 'proof.json'

        path.write_bytes(encoded)

        code, audit = invoke(
            session.verify_args(str(path))
        )

        if code:
            raise HistoryConflict(
                'Archived certificate failed independent reverification'
            )

    return {
        'problem': problem,

        'job': {
            'id': 'archive-' + attempt['job_id'],
            'state': 'done',

            'result': {
                'status': 'PROVED',
                'verified': True,
                'lean': 'NOT_RUN',
                'output': 'Historical certificate reverified.\n' + audit,
                'certificate': certificate,
                'source': None,

                'rendered': certificate_renderings(
                    certificate,
                    problem['mode']
                )
            }
        }
    }
