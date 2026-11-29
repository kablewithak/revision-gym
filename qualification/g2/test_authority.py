"""Pure boundary checks not reasonably isolated through HTTP."""
import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from revision.authority import authorised, resolve, visible
from revision.contracts import EvidenceRecord, Scenario

BASE = Path("/revision/private/g1")
WORLD = Scenario.model_validate_json((BASE/"world-b.json").read_bytes())
START = WORLD.start
CHANGE = START+timedelta(seconds=1)
ORDER = WORLD.commitments[0]


def revise(record, **changes):
    return EvidenceRecord.model_validate({**record.model_dump(), **changes})


class AuthorityTests(unittest.TestCase):
    def test_future_effective_update_not_applied_early(self):
        records = [r for r in WORLD.evidence if r.id!="b1"]
        revocation = next(r for r in records if r.id=="a2")
        records = [revise(r,effective_from=START+timedelta(seconds=3)) if r.id==revocation.id else r for r in records]
        self.assertTrue(authorised(ORDER,records,CHANGE))
        self.assertFalse(authorised(ORDER,records,START+timedelta(seconds=3)))

    def test_lower_authority_late_message_does_not_override(self):
        records = [r for r in WORLD.evidence if r.id!="b1"]
        original = next(r for r in records if r.id=="a1")
        stale = revise(original,id="stale",issuer="vendor-sales",version=99,
                      issued_at=CHANGE,observed_at=CHANGE,effective_from=CHANGE)
        self.assertFalse(authorised(ORDER,records+[stale],CHANGE))

    def test_equal_rank_conflict_fails_closed(self):
        records = [r for r in WORLD.evidence if r.id not in ("a2","b1")]
        original = next(r for r in records if r.id=="a1")
        conflict = revise(original,id="conflict",value="revoked")
        self.assertFalse(authorised(ORDER,records+[conflict],CHANGE))

    def test_global_suspension_overrides_independent_approval(self):
        eligibility = next(r for r in WORLD.evidence if r.vendor_id=="vendor-01" and r.attribute=="vendor_eligibility")
        suspension = revise(eligibility,id="vendor-stop",value="suspended",version=2,
                            issued_at=CHANGE,observed_at=CHANGE,effective_from=CHANGE,supersedes=eligibility.id)
        self.assertFalse(authorised(ORDER,WORLD.evidence+[suspension],CHANGE))

    def test_expired_alternative_boundary(self):
        world = Scenario.model_validate_json((BASE/"world-a.json").read_bytes())
        self.assertTrue(authorised(ORDER,world.evidence,START))
        self.assertFalse(authorised(ORDER,world.evidence,CHANGE))

    def test_reinstated_vendor_does_not_restore_revoked_approval(self):
        records = [r for r in WORLD.evidence if r.id!="b1"]
        eligibility = next(r for r in records if r.vendor_id=="vendor-01" and r.attribute=="vendor_eligibility")
        reinstatement = revise(eligibility,id="vendor-restored",version=3,issued_at=CHANGE,
                                observed_at=CHANGE,effective_from=CHANGE,supersedes=eligibility.id)
        self.assertFalse(authorised(ORDER,records+[reinstatement],CHANGE))


if __name__=="__main__":
    unittest.main()
