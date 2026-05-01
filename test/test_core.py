
try:
    with open('debug.log', 'w', encoding='utf-8') as f:
        import sys
        import os
        sys.path.append(os.getcwd())

        f.write("Start\n")
        try:
            from src_core.service import PowerService
            f.write("Import successful\n")
        except Exception as e:
            f.write(f"Import failed: {str(e)}\n")
            raise

        params = {
            'topology': 'buck',
            'Vin': 48.0,
            'Vout': 12.0,
            'Iout': 5.0,
            'Fs': 100.0
        }

        f.write("Testing analyze_circuit...\n")
        # Direct verify
        # l, c, d = PowerEngine.calculate_ideal('buck', 48, 12, 5, 100)
        # f.write(f"Ideal: {l}, {c}, {d}\n")

        result = PowerService.analyze_circuit(params)
        f.write(f"Result keys: {str(result.keys())}\n")

        if 'error' in result:
            f.write(f"Error: {result['error']}\n")
        else:
            f.write("Success\n")
            f.write(f"Reasoning: {result['ai_reasoning']}\n")

except Exception as e:
    with open('debug.log', 'a', encoding='utf-8') as f:
        import traceback
        traceback.print_exc(file=f)

