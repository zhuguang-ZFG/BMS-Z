"""Reproducible ideal examples for the reference-ground lesson."""


def evidence():
    return {
        'kind': 'ideal-voltage-reference-and-return-path-demos',
        'assumptions': (
            'The battery, meter, and ADC scale are idealized teaching models. '
            'The copper resistance and current are a separate illustrative return-path example. '
            'No physical board measurement is claimed.'
        ),
        'battery_probe_readings': {
            'battery_v': 9.0,
            'red_positive_black_negative_v': 9.0,
            'red_negative_black_positive_v': -9.0,
            'pair_sum_v': 0.0,
        },
        'reference_change': {
            'positive_node_relative_to_negative_v': 9.0,
            'negative_node_relative_to_positive_v': -9.0,
            'difference_between_nodes_v': 9.0,
        },
        'shared_return': {
            'illustrative_resistance_ohm': 0.1,
            'illustrative_current_a': 1.0,
            'voltage_drop_v': 0.1,
            'equation': 'V=I*R',
        },
        'adc_scale': {
            'reference_v': 3.3,
            'resolution_bits': 12,
            'ideal_codes': 4096,
            'lsb_v': 0.0008056640625,
            'offset_v': 0.1,
            'offset_lsb': 124.12121212121212,
            'interpretation': (
                'about 124 ideal LSB, close to a 7-bit code span; only if this differential '
                'offset enters the ADC input relative to its own reference'
            ),
        },
        'dc_to_ac_order': {
            'ideal_capacitor_in_dc_steady_state': 'open circuit',
            'ideal_inductor_in_dc_steady_state': 'short circuit',
            'saturated_amplifier_small_signal_model': (
                'not valid around the intended linear operating point'
            ),
        },
    }


def cases():
    values = evidence()
    return {
        'battery': values['battery_probe_readings'],
        'return': values['shared_return'],
        'adc': values['adc_scale'],
        'dc': values['dc_to_ac_order'],
    }
