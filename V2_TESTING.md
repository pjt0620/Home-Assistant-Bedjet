# BedJet V2 Compatibility Testing Guide

This guide will help test and validate V2 compatibility.

## Pre-Testing Checklist

- [ ] BedJet V2 device (not V3)
- [ ] Device is powered on and in range
- [ ] MAC address identified via `sudo hcitool lescan`
- [ ] Python dependencies installed

## Test 1: Basic Connection

```bash
python3 bedjet_diagnostic.py -m XX:XX:XX:XX:XX:XX -v
```

**Expected Results:**
- ✅ Should connect successfully
- ✅ Should read device name
- ✅ Should subscribe to status notifications

**If this fails:** Connection issue, check Bluetooth setup

## Test 2: Status Packet Analysis

Once connected, select option `2` (Show raw status packet)

**Look for:**
- `packet_format` value - What is it?
  - V3 uses: `0x56` (86 decimal)
  - V2 might use: `0x05` (5 decimal) or other
- `packet_type` value - Should be `0x01` for status
- All temperature values - Are they reasonable?

**Record the output and packet_format value!**

## Test 3: Mode Control

Try each mode (options 10-15):
- [ ] Turn OFF (option 10)
- [ ] Set COOL (option 11)
- [ ] Set HEAT (option 12)
- [ ] Set TURBO (option 13)
- [ ] Set DRY (option 14)
- [ ] Set EXTENDED HEAT (option 15)

**For each mode:**
- Does the BedJet respond?
- Does the status update correctly?
- Record which byte shows the mode (likely byte 9)

## Test 4: Temperature Control

Test temperature setting (option 20):
- [ ] Try setting 70°F
- [ ] Try setting 75°F
- [ ] Try setting 80°F

**Check:**
- Does temperature actually change?
- Does status show correct target temp?
- Is the temperature accurate?

**If temperatures are wrong:** May need V2-specific formula adjustment

## Test 5: Fan Control

Test fan speed (option 30):
- [ ] Set to 50%
- [ ] Set to 75%
- [ ] Set to 100%

**Check:**
- Does fan speed change?
- Is status reporting correct percentage?

## Test 6: Advanced Features

- [ ] Fan UP/DOWN (options 31-32) - Does it increment by 5%?
- [ ] Temp UP/DOWN (options 22-23) - Does it increment by 1°?
- [ ] Runtime setting (option 40) - Can you set a timer?

## Test 7: Biorhythm (If V2 has this feature)

- [ ] Activate M1 (option 50)
- [ ] Activate M2 (option 51)
- [ ] Activate M3 (option 52)

**Expected:** May not work if V2 doesn't have biorhythm

## Common V2 Issues & Fixes

### Issue: Temperature is wrong by several degrees

**Cause:** Using V3 formula on V2 device

**Fix:** Edit `bedjet_enhanced.py`, change line ~158 to force V2 formula:

```python
def encode_set_temp_fahrenheit(temp_f: float) -> bytes:
    """Force V2 encoding"""
    temp_f = max(66, min(109, int(temp_f)))
    temp_byte = int((temp_f - 60) / 9) + (temp_f - 66) + 0x26
    return bytes([BedjetCommand.CMD_SET_TEMP, temp_byte])
```

### Issue: Mode detection shows wrong mode

**Cause:** V2 might use bytes 13-14 instead of byte 9

**Fix:** Edit `bedjet_enhanced.py`, update mode parsing in `decode_status_packet()`:

```python
# Try legacy V2 method if byte 9 doesn't work
if len(data) > 14:
    if data[14] == 0x50 and data[13] == 0x14:
        mode = BedjetMode.MODE_STANDBY
    elif data[14] == 0x34:
        mode = BedjetMode.MODE_COOL
    # etc...
```

### Issue: Status packet is different length

**Cause:** V2 may have shorter status packets

**Fix:** The decoder should handle this (already has length checks), but note the actual length for documentation

## V2-Specific Configuration

If you find V2 needs different settings, create a V2 config:

```json
{
  "bedjet_version": "v2",
  "use_legacy_temp_formula": true,
  "use_legacy_mode_detection": true,
  "expected_packet_format": 5
}
```

## Reporting Results

Please report your findings! Create an issue with:

1. **Hardware:** BedJet V2 model number
2. **Connection:** Success/failure
3. **packet_format value:** From raw status
4. **Working features:** List what works
5. **Broken features:** List what doesn't work
6. **Raw status packet:** First 30 bytes in hex

Example format:
```
V2 Model: BEDJET-V2-XXXX
Connection: ✅ Success
packet_format: 0x05 (not 0x56)
Working: Off, Cool, Heat, Fan control, Temp control
Not Working: Biorhythm presets
Temperature: Needs V2 formula
Raw packet: 00 05 1E 01 00 00 00 4E 50 01 09 04 00 26 5A ...
```

## V2-Specific Branch

If V2 needs modifications, we can create a V2-specific version with:
- Forced V2 temperature formula
- Legacy mode detection
- Adjusted packet parsing
- V2-tested documentation

## Next Steps

Based on test results:
1. Document V2 differences
2. Add V2 auto-detection if possible
3. Create V2 configuration options
4. Update documentation with V2 compatibility notes
