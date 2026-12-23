"""Display numbers only. Never used to validate, save, or analyze answers."""
from importlib import import_module
import re

# Details that appear after other main questions still belong to their subject.
PARENTS = {'fraud': {'q2': 'q1',
           'q4': 'q3',
           'amount_status': 'q3',
           'amount': 'q3',
           'value_status': 'q3',
           'value': 'q3',
           'q8': 'q6',
           'victim_count': 'case_role',
           'victim_number': 'case_role',
           'recovery': 'q3',
           'recovery_amount_status': 'q3',
           'recovery_amount': 'q3',
           'deposit_status': 'q3',
           'deposit_amount': 'q3',
           'recovery_scope': 'q3',
           'settlement': 'q6',
           'settlement_scope': 'q6',
           'no_punishment': 'q6',
           'prior_record': 'case_role',
           'prior_kind': 'case_role'},
 'theft': {'t_quantity': 't_q4',
           't_value': 't_q4',
           't_b1': 't_q6',
           't_b2': 't_q6',
           't_b3': 't_q6',
           't_b4': 't_q6',
           't_u': 't_q6',
           't_source': 't_q7',
           't_q8a': 't_q7',
           't_q8b': 't_q7'},
 'assault': {'a_contact': 'a_q1',
             'a_family': 'a_q2',
             'a_date': 'a_q5',
             'a_medical': 'a_q6',
             'a_cause': 'a_q6',
             'a_special': 'a_q3',
             'a_procedure': 'a_role',
             'a_proc_when': 'a_role',
             'a_proc_source': 'a_role'},
 'injury': {'i_family': 'i_q3',
            'i_treatment': 'i_q4',
            'i_date': 'i_q6',
            'i_record_source': 'i_q7',
            'i_record_content': 'i_q7',
            'i_record_when': 'i_q7',
            'i_special': 'i_q6'},
 'intimidation': {'h_date': 'h_receipt',
                  'h_material_source': 'h_q7',
                  'h_material_content': 'h_q7',
                  'h_procedure': 'h_role',
                  'h_proc_when': 'h_role',
                  'h_proc_source': 'h_role',
                  'h_special': 'h_q1'},
 'defamation': {'d_date': 'd_q6',
                'd_material_source': 'd_q7',
                'd_material_content': 'd_q7',
                'd_procedure': 'd_role'}}


def display_map(crime):
    module = import_module(crime + '_questionnaire')
    fields = [field for page in (1,2,3) for (field,) in module.groups_for(page, {}, include_conditional=True)]
    result = {}; counters = {}; main = 0; previous = None
    for field in fields:
        if not field.optional and not field.conditions:
            main += 1
            number = f'{main:02d}'
            result[field.key] = {'number':number, 'parent':'', 'label':re.sub(r'^(?:Q\d+(?:-[A-Z])?|[A-Z]\d*)\s*·\s*', '', field.label)}
            previous = field.key
        else:
            parent = PARENTS.get(crime, {}).get(field.key)
            if parent is None:
                parent = next((c[0] for c in field.conditions if c[0] in result), previous)
            # A conditional child shares its nearest basic ancestor's number.
            while result[parent]['parent']:
                parent = result[parent]['parent']
            counters[parent] = counters.get(parent,0) + 1
            result[field.key] = {'number':result[parent]['number']+'-'+str(counters[parent]), 'parent':parent, 'label':re.sub(r'^(?:Q\d+(?:-[A-Z])?|[A-Z]\d*)\s*·\s*', '', field.label)}
    return result


def question_display(crime, key):
    return display_map(crime)[key]
