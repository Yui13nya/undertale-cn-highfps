# Undertale CN High-FPS Builder
# Copyright (C) 2026 Contributors
# Licensed under GNU GPL v3.0 or later (see LICENSE).
"""Inspect and normalize Steam UNDERTALE v1.08 data.win for UndertaleModTool.

Supports:
  - Standard Steam v1.08 data.win (vanilla English or modern UMT-built Chinese patches)
  - Legacy binary-appended Chinese patches (e.g. 2019 Tieba v1.08 data.win), where:
      * Relocated Chinese FONT structs and extra TPAGs were appended to the end of STRG
      * Translated UTF-8 strings were appended after AUDO (with char-count prefixes)
      * TXTR PNG blobs were packed without 128-byte alignment
      * Extra font TPAG sheet indices may be off by +1 relative to 0-based TXTR indices

Never modifies the original data.win in place; writes normalized artifacts to work_dir.
"""
import json
import os
import struct


def parse_chunks(data: bytes) -> dict:
    if data[:4] != b"FORM":
        raise ValueError("Not a valid GameMaker IFF FORM data.win file.")
    chunks = {}
    pos = 8
    total = len(data)
    while pos + 8 <= total:
        name = data[pos : pos + 4].decode("ascii", "replace")
        size = struct.unpack_from("<I", data, pos + 4)[0]
        chunks[name] = (pos, size)
        pos += 8 + size
    return chunks


def read_cstr(data: bytes, off: int) -> str:
    end = data.find(b"\x00", off)
    if end < 0:
        end = len(data)
    return data[off:end].decode("utf-8", "replace")


def parse_font_record(data: bytes, p: int) -> dict:
    # GMS 1.4 FONT item header = 44 bytes before glyph pointer table
    (
        name_p,
        disp_p,
        em,
        bold,
        italic,
        rstart,
        chset,
        aa,
        rend,
        tpag_p,
        sx,
        sy,
        gcnt,
    ) = struct.unpack_from("<IIIIIHBBIIffI", data, p)
    gptrs = struct.unpack_from(f"<{gcnt}I", data, p + 44)
    if gcnt > 0:
        last_g = gptrs[-1]
        kcnt = struct.unpack_from("<H", data, last_g + 14)[0]
        end = last_g + 16 + kcnt * 4
    else:
        end = p + 44
    return {
        "p": p,
        "end": end,
        "name": read_cstr(data, name_p),
        "display": read_cstr(data, disp_p),
        "em": em,
        "bold": bool(bold),
        "italic": bool(italic),
        "rstart": rstart,
        "chset": chset,
        "aa": aa,
        "rend": rend,
        "tpag_p": tpag_p,
        "sx": sx,
        "sy": sy,
        "gcnt": gcnt,
        "gptrs": gptrs,
    }


def extract_txtr_pngs(data: bytes, txtr_off: int, txtr_end: int):
    tcnt = struct.unpack_from("<I", data, txtr_off + 8)[0]
    tptrs = struct.unpack_from(f"<{tcnt}I", data, txtr_off + 12)
    items = []
    dims = []
    misaligned = False
    for tp in tptrs:
        scaled, blob = struct.unpack_from("<II", data, tp)
        if blob % 128 != 0:
            misaligned = True
        if data[blob : blob + 8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"Expected PNG signature at TXTR blob 0x{blob:08X}")
        w, h = struct.unpack_from(">II", data, blob + 16)
        pos = blob + 8
        while pos < txtr_end:
            clen = struct.unpack_from(">I", data, pos)[0]
            ctype = data[pos + 4 : pos + 8]
            pos += 12 + clen
            if ctype == b"IEND":
                break
        items.append((scaled, data[blob:pos]))
        dims.append((w, h))
    return tcnt, items, dims, misaligned


def inspect_and_normalize(data_win_path: str, work_dir: str) -> dict:
    """Analyze data.win.

    Returns a dict:
      - mode: 'standard' (UTMT can load directly) or 'legacy_cn' (repacked + JSONs written)
      - repacked_path: path to UTMT-readable data.win (when mode == 'legacy_cn')
      - cn_strings_path / cn_fonts_path: extracted Chinese metadata (when mode == 'legacy_cn')
      - stats: summary counts
    """
    os.makedirs(work_dir, exist_ok=True)
    with open(data_win_path, "rb") as f:
        raw = f.read()

    chunks = parse_chunks(raw)
    for req in ("GEN8", "FONT", "TPAG", "STRG", "TXTR", "AUDO"):
        if req not in chunks:
            raise ValueError(f"Missing required chunk '{req}' in {data_win_path}")

    font_off, font_sz = chunks["FONT"]
    font_end = font_off + 8 + font_sz
    fcnt = struct.unpack_from("<I", raw, font_off + 8)[0]
    fptrs = list(struct.unpack_from(f"<{fcnt}I", raw, font_off + 12))
    relocated_fonts = [
        (i, p) for i, p in enumerate(fptrs) if p < font_off + 8 or p >= font_end
    ]

    strg_off, strg_sz = chunks["STRG"]
    strg_end = strg_off + 8 + strg_sz
    scnt = struct.unpack_from("<I", raw, strg_off + 8)[0]
    sptrs = list(struct.unpack_from(f"<{scnt}I", raw, strg_off + 12))
    oob_strings = [
        (i, p) for i, p in enumerate(sptrs) if p < strg_off + 8 or p >= strg_end
    ]

    txtr_off, txtr_sz = chunks["TXTR"]
    txtr_end = txtr_off + 8 + txtr_sz
    tcnt, txtr_items, txtr_dims, txtr_misaligned = extract_txtr_pngs(
        raw, txtr_off, txtr_end
    )

    if not relocated_fonts and not oob_strings and not txtr_misaligned:
        return {
            "mode": "standard",
            "stats": {
                "fonts": fcnt,
                "strings": scnt,
                "textures": tcnt,
            },
        }

    # Legacy binary-appended Chinese patch detected -> extract & normalize cleanly!
    buf = bytearray(raw)

    # 1. Recover original sequential in-chunk FONT offsets for all fcnt slots
    seq_font_ptrs = []
    cur = font_off + 12 + fcnt * 4
    for _ in range(fcnt):
        rec = parse_font_record(raw, cur)
        seq_font_ptrs.append(cur)
        cur = rec["end"]

    # Extract relocated fonts and resolve global TXTR sheet offset (0 vs -1) across all of them.
    # Checking globally prevents collisions when two fonts share identical sheet dimensions
    # (e.g., fnt_maintext and fnt_plain are both 4096x256; fnt_comicsans and fnt_papyrus are both 4096x512).
    parsed_reloc = []
    for idx, p in relocated_fonts:
        rec = parse_font_record(raw, p)
        tvals = struct.unpack_from("<11H", raw, rec["tpag_p"])
        parsed_reloc.append((idx, rec, tvals))

    sheet_delta = None
    for cand_delta in (0, -1):
        ok = True
        for _, _, tvals in parsed_reloc:
            src_w, src_h, raw_sheet = tvals[2], tvals[3], tvals[10]
            ti = raw_sheet + cand_delta
            if not (0 <= ti < tcnt and txtr_dims[ti] == (src_w, src_h)):
                ok = False
                break
        if ok:
            sheet_delta = cand_delta
            break
    if sheet_delta is None:
        raise ValueError(
            "Cannot consistently match relocated Chinese fonts to TXTR sheets (neither delta=0 nor delta=-1 matches)."
        )

    cn_fonts = []
    for idx, rec, tvals in parsed_reloc:
        raw_sheet = tvals[10]
        txtr_index = raw_sheet + sheet_delta

        glyphs = []
        for gp in rec["gptrs"]:
            ch, x, y, w, h, sh, off, kc = struct.unpack_from("<HHHHHHhH", raw, gp)
            kerns = []
            for ki in range(kc):
                other, amt = struct.unpack_from("<Hh", raw, gp + 16 + ki * 4)
                kerns.append([other, amt])
            glyphs.append([ch, x, y, w, h, sh, off, kerns])

        cn_fonts.append(
            {
                "index": idx,
                "name": rec["name"],
                "display": rec["display"],
                "em": rec["em"],
                "bold": rec["bold"],
                "italic": rec["italic"],
                "rstart": rec["rstart"],
                "chset": rec["chset"],
                "aa": rec["aa"],
                "rend": rec["rend"],
                "sx": rec["sx"],
                "sy": rec["sy"],
                "tpag": list(tvals[:10]),
                "raw_sheet": raw_sheet,
                "txtr_index": txtr_index,
                "glyphs": glyphs,
            }
        )
        # Restore original sequential pointer inside FONT chunk
        struct.pack_into("<I", buf, font_off + 12 + idx * 4, seq_font_ptrs[idx])

    # 2. Walk sequential original strings inside STRG chunk (first scnt strings)
    cur = strg_off + 12 + scnt * 4
    seq_str_ptrs = []
    for _ in range(scnt):
        slen = struct.unpack_from("<I", raw, cur)[0]
        seq_str_ptrs.append(cur)
        cur += 4 + slen + 1
    strg_real_end = cur

    cn_strings = {}
    for i, p in enumerate(sptrs):
        if p != seq_str_ptrs[i]:
            # Read NUL-terminated UTF-8 string (avoids char-count vs UTF-8 byte-len bugs)
            nul = raw.find(b"\x00", p + 4)
            if nul < 0:
                raise ValueError(f"Unterminated string at 0x{p:08X} for STRG[{i}]")
            cn_strings[str(i)] = raw[p + 4 : nul].decode("utf-8")
            struct.pack_into("<I", buf, strg_off + 12 + i * 4, seq_str_ptrs[i])

    # 3. Extract all AUDO audio blobs cleanly (dropping appended Chinese strings after AUDO)
    audo_off, _ = chunks["AUDO"]
    acnt = struct.unpack_from("<I", raw, audo_off + 8)[0]
    aptrs = struct.unpack_from(f"<{acnt}I", raw, audo_off + 12)
    audo_blobs = [
        raw[p + 4 : p + 4 + struct.unpack_from("<I", raw, p)[0]] for p in aptrs
    ]

    # 4. Rebuild cleanly from strg_real_end onward (STRG 128B-aligned + TXTR 128B-aligned + AUDO 4B-aligned)
    # No chunk prior to TXTR stores absolute file offsets into TXTR or AUDO.
    out = bytearray(buf[:strg_real_end])
    while len(out) % 128 != 0:
        out.append(0)
    struct.pack_into("<I", out, strg_off + 4, len(out) - (strg_off + 8))

    # TXTR
    new_txtr_off = len(out)
    out += b"TXTR\x00\x00\x00\x00"
    out += struct.pack("<I", tcnt)
    tptr_table_off = len(out)
    out += b"\x00" * (tcnt * 4)
    thead_offs = []
    for scaled, _ in txtr_items:
        thead_offs.append(len(out))
        out += struct.pack("<II", scaled, 0)
    for i, hoff in enumerate(thead_offs):
        struct.pack_into("<I", out, tptr_table_off + i * 4, hoff)
    for i, (_, png) in enumerate(txtr_items):
        while len(out) % 128 != 0:
            out.append(0)
        struct.pack_into("<I", out, thead_offs[i] + 4, len(out))
        out += png
    while len(out) % 4 != 0:
        out.append(0)
    struct.pack_into("<I", out, new_txtr_off + 4, len(out) - (new_txtr_off + 8))

    # AUDO
    new_audo_off = len(out)
    out += b"AUDO\x00\x00\x00\x00"
    out += struct.pack("<I", acnt)
    aptr_table_off = len(out)
    out += b"\x00" * (acnt * 4)
    for i, blob in enumerate(audo_blobs):
        while len(out) % 4 != 0:
            out.append(0)
        struct.pack_into("<I", out, aptr_table_off + i * 4, len(out))
        out += struct.pack("<I", len(blob)) + blob
    struct.pack_into("<I", out, new_audo_off + 4, len(out) - (new_audo_off + 8))

    # Update FORM size
    struct.pack_into("<I", out, 4, len(out) - 8)

    repacked_path = os.path.join(work_dir, "clean_repacked.win")
    cn_strings_path = os.path.join(work_dir, "cn_strings.json")
    cn_fonts_path = os.path.join(work_dir, "cn_fonts.json")
    with open(repacked_path, "wb") as f:
        f.write(out)
    with open(cn_strings_path, "w", encoding="utf-8") as f:
        json.dump(cn_strings, f, ensure_ascii=False)
    with open(cn_fonts_path, "w", encoding="utf-8") as f:
        json.dump(cn_fonts, f, ensure_ascii=False)

    return {
        "mode": "legacy_cn",
        "repacked_path": repacked_path,
        "cn_strings_path": cn_strings_path,
        "cn_fonts_path": cn_fonts_path,
        "stats": {
            "fonts": fcnt,
            "relocated_fonts": len(cn_fonts),
            "total_glyphs": sum(len(x["glyphs"]) for x in cn_fonts),
            "strings": scnt,
            "cn_strings": len(cn_strings),
            "textures": tcnt,
            "audio": acnt,
        },
    }
