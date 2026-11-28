from afla.storage import RecordStore


def test_records_and_csv(tmp_path):
    s = RecordStore(str(tmp_path))
    s.add_fig(seq=1, verdict="CLEAN", forced=0, cycle_ms=1500)
    s.add_fig(seq=2, verdict="SUSPICIOUS", forced=1, cycle_ms=1700)
    summ = s.summary()
    assert summ["total"] == 2 and summ["suspicious"] == 1 and summ["forced"] == 1
    assert abs(summ["reject_rate"] - 0.5) < 1e-9
    csv = s.csv()
    assert csv.splitlines()[0].startswith("batch,seq")
    assert len(csv.splitlines()) == 3
    b = s.new_batch("lot-2")
    assert s.summary()["total"] == 0 and s.batch_id == b
    assert len(s.batches()) == 2
