
#!/usr/bin/env python2
# -*- coding: utf-8 -*-

import argparse
import json
import sys
import os
from datetime import datetime
from collections import defaultdict

EXPECTED_FLOWS = [
    'TARGET_REQ_FLOW',
    'TARGET_RESP_FLOW',
    'PROXY_RESP_FLOW'
]


def parse_args():
    parser = argparse.ArgumentParser(
        description='Apigee API Proxy log analyzer'
    )

    parser.add_argument(
        '-f', '--file',
        default='apiproxy.log',
        help='Log fajl (default: apiproxy.log)'
    )

    parser.add_argument(
        '-c', '--company',
        help='Vevokod (companyCode)'
    )

    parser.add_argument(
        '--user',
        help='Felhasznalo (userCode)'
    )

    parser.add_argument(
        '--requestid',
        help='Request ID'
    )

    parser.add_argument(
        '--from',
        dest='date_from',
        help='Kezdo idopont: YYYY-MM-DD HH:MM:SS'
    )

    parser.add_argument(
        '--to',
        dest='date_to',
        help='Zaro idopont: YYYY-MM-DD HH:MM:SS'
    )

    parser.add_argument(
        '--flow',
        help='Flow szures'
    )

    parser.add_argument(
        '-o', '--output',
        default='apiproxy_errors.txt',
        help='Hibakimeneti fajl'
    )

    parser.add_argument(
        '--context',
        type=int,
        default=3,
        help='Hiba elotti/utani logok szama'
    )

    parser.add_argument(
        '--all',
        action='store_true',
        help='Minden tranzakcio listazasa'
    )

    parser.add_argument(
        '--summary',
        action='store_true',
        help='Csak osszesites'
    )
    
    parser.add_argument(
        '--client-id',
        help='Client ID szures'
    )

    parser.add_argument(
        '--app-name',
        help='Applikacio neve szerinti szures'
    )

    return parser.parse_args()


def parse_date(value):
    if not value:
        return None

    return datetime.strptime(
        value, '%Y-%m-%d %H:%M:%S'
    )


def parse_log(line):
    try:
        return json.loads(line)
    except (ValueError, TypeError):
        return None


def get_timestamp(log):
    value = log.get('time', '')

    try:
        return datetime.strptime(
            value[:19],
            '%Y-%m-%d %H:%M:%S'
        )
    except (ValueError, TypeError):
        return None


def load_logs(filename):
    logs = []

    with open(filename, 'r') as f:
        for line_number, line in enumerate(f, 1):

            log = parse_log(line)

            if log is None:
                continue

            log['_line'] = line_number
            logs.append(log)

    return logs


def filter_logs(logs, args):
    date_from = parse_date(args.date_from)
    date_to = parse_date(args.date_to)

    result = []

    for log in logs:

        if args.company:
            if log.get('companyCode') != args.company:
                continue

        if args.user:
            if log.get('userCode') != args.user:
                continue

        if args.requestid:
            if log.get('requestid') != args.requestid:
                continue

        if args.flow:
            if log.get('flow') != args.flow:
                continue

        if args.client_id:
            if log.get('client_id') != args.client_id:
                continue

        if args.app_name:
            if log.get('app_name') != args.app_name:
                continue

        timestamp = get_timestamp(log)

        if date_from or date_to:
            if timestamp is None:
                continue

        if date_from and timestamp < date_from:
            continue

        if date_to and timestamp > date_to:
            continue

        result.append(log)

    return result


def group_transactions(logs):
    transactions = defaultdict(list)

    for log in logs:
        request_id = log.get('requestid')

        if not request_id:
            continue

        transactions[request_id].append(log)

    for request_id in transactions:
        transactions[request_id].sort(
            key=lambda x: (
                get_timestamp(x) or datetime.min,
                x.get('_line', 0)
            )
        )

    return transactions


def analyze_transaction(logs):
    flows = [
        log.get('flow')
        for log in logs
        if log.get('flow') in EXPECTED_FLOWS
    ]

    missing = []

    for flow in EXPECTED_FLOWS:
        if flow not in flows:
            missing.append(flow)

    ordered = []
    position = -1

    for flow in flows:
        try:
            new_position = EXPECTED_FLOWS.index(flow)
        except ValueError:
            continue

        if new_position < position:
            ordered.append(flow)

        position = new_position

    duplicates = []

    for flow in EXPECTED_FLOWS:
        if flows.count(flow) > 1:
            duplicates.append(flow)

    errors = []

    if missing:
        errors.append('Hianyzo flow: ' + ', '.join(missing))

    if ordered:
        errors.append('Hibas sorrend: ' + ', '.join(ordered))

    if duplicates:
        errors.append('Ismetlodo flow: ' + ', '.join(duplicates))

    return errors


def format_log(log):
    return (
        '[LINE %s] %s | %s | %s | %s | %s'
        % (
            log.get('_line', '?'),
            log.get('time', ''),
            log.get('flow', ''),
            log.get('companyCode', ''),
            log.get('requestid', ''),
            log.get('uri', '')
        )
    )


def write_report(filename, errors, all_logs, context):

    with open(filename, 'w') as f:

        f.write('APIGEE API PROXY LOG ANALYSIS\n')
        f.write('=' * 80 + '\n\n')

        f.write('Hibas tranzakciok: %s\n\n' % len(errors))

        for index, (request_id, logs, problems) in enumerate(
            errors, 1
        ):

            f.write('\n')
            f.write('#%s REQUEST ID: %s\n' % (
                index, request_id
            ))

            f.write('Company: %s\n' %
                    logs[0].get('companyCode', ''))

            f.write('User: %s\n' %
                    logs[0].get('userCode', ''))

            f.write('Problemak:\n')

            for problem in problems:
                f.write('  - %s\n' % problem)

            f.write('\nElozo esemenyek / aktualis / kovetkezo:\n')

            first_line = min(
                log['_line'] for log in logs
            )

            last_line = max(
                log['_line'] for log in logs
            )

            start = max(1, first_line - context)
            end = last_line + context

            for log in all_logs:
                if start <= log['_line'] <= end:
                    f.write(format_log(log) + '\n')

            f.write('\n' + '-' * 80 + '\n')

    print('Hibajelentes mentve: %s' % filename)


def main():

    args = parse_args()

    if not os.path.isfile(args.file):
        print('HIBA: Nem talalhato a fajl: %s' % args.file)
        sys.exit(1)

    print('Log betoltese: %s' % args.file)

    logs = load_logs(args.file)

    print('Betoltott logok: %s' % len(logs))

    filtered = filter_logs(logs, args)

    print('Szurt logok: %s' % len(filtered))

    transactions = group_transactions(filtered)

    errors = []
    valid = 0

    for request_id, tx_logs in transactions.items():

        problems = analyze_transaction(tx_logs)

        if problems:
            errors.append((
                request_id,
                tx_logs,
                problems
            ))
        else:
            valid += 1

    print('\nEredmeny:')
    print('Tranzakciok: %s' % len(transactions))
    print('Hibas tranzakciok: %s' % len(errors))
    print('Hibatlan tranzakciok: %s' % valid)

    if args.all:
        for request_id, tx_logs in transactions.items():
            print('\nREQUEST: %s' % request_id)

            for log in tx_logs:
                print(format_log(log))

    if not args.summary:
        write_report(
            args.output,
            errors,
            logs,
            max(0, args.context)
        )


if __name__ == '__main__':
    main()
