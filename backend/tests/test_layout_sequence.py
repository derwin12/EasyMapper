from seqmapper.layout import load_layout
from seqmapper.sequence import load_sequence


def test_layout_models_groups_submodels(show_dir):
    layout = load_layout(show_dir)
    assert {t.name for t in layout.models} == {"Arch-1", "Arch-2", "Mega Tree", "Matrix Left"}
    group = layout.targets["Group - Arches"]
    assert group.is_group and group.members == ["Arch-1", "Arch-2"]
    assert layout.targets["Mega Tree"].submodels == ["Star Ring"]


def test_sequence_lists_only_rows_with_effects(vendor_xsq):
    seq = load_sequence(vendor_xsq)
    assert seq.frame_ms == 25
    assert seq.duration_s == 10.0
    assert seq.timing_tracks == ["Beats"]
    by_name = {s.name: s for s in seq.sources}
    assert set(by_name) == {"Arches", "MegaTree", "Matrix"}
    assert by_name["MegaTree"].effects == 3            # submodel effect counted
    assert by_name["MegaTree"].sub_rows == ["Star"]


def test_sequence_head_tags_are_read(tmp_path):
    from seqmapper.sequence import load_sequence
    xsq = tmp_path / "s.xsq"
    xsq.write_text(
        "<xsequence><head><version>2026.14</version><author>Vendor</author><author-email/>"
        "<song>It&amp;amp;apos;s Song</song><artist>Artist</artist><sequenceTiming>25 ms</sequenceTiming>"
        "<sequenceDuration>12.5</sequenceDuration></head><ElementEffects/></xsequence>"
    )
    seq = load_sequence(xsq)
    assert seq.meta == {"version": "2026.14", "author": "Vendor", "song": "It's Song", "artist": "Artist"}
    assert seq.frame_ms == 25 and seq.duration_s == 12.5
