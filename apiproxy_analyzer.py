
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
