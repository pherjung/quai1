import pandas as pd
import numpy as np
from exchange.models import Request_tendency, Request_tendency_possibility



def return_accepted_df(start, end, accepted_requests):
    '''
    Save all possibilities
    start: Datetime object
    end: Datetime object
    accepted_requests: Queryset of Request_tendency
    '''
    # date_range = pd.date_range(log.first().request.start_date, log.first().request.end_date)
    date_range = pd.date_range(start, end)
    numbers = [id for id in range(len(accepted_requests))]
    # As owner comes from giver_shifts, I don't get each owner of each accepted_requests
    # users = accepted_requests.values_list('giver_shifts__owner', flat=True)
    users = [accepted_requests[i].giver_shifts.order_by().distinct().values_list('owner', flat=True) for i in numbers]
    multi_index = pd.MultiIndex.from_arrays([numbers, users], names=('index', 'donors'))
    df = pd.DataFrame(columns=date_range, index=multi_index)
    # users_more_days should be constructed outside this function
    users_more_days = {}
    for pos, acc in enumerate(accepted_requests):
        donor = acc.giver_shifts.first().owner.id
        user_date_range = pd.date_range(acc.start_date, acc.end_date)
        values_raw = df.columns.isin(user_date_range)
        # Keep only users swaping more than 1 day
        if np.count_nonzero(values_raw == True) > 1:
            users_more_days[donor] = user_date_range.to_list()

        values = list(map(lambda x: donor if x else False, values_raw))
        df.iloc[pos] = values

    return df, users_more_days


def construct_possibilities(df):
    '''
    df: DataFrame
    '''
    all_ways = list(map(lambda x: df[x], df))
    all_possibility_idx = pd.MultiIndex.from_product(all_ways)
    all_possibilities = all_possibility_idx.to_frame(index=False)
    to_bool = all_possibilities.all(axis=1)
    keep_true = to_bool.loc[to_bool == True]
    return all_possibilities.loc[all_possibilities.index.isin(keep_true.index)]


def remove_illegal_first_last(wished_tendency, users_more_days, all_possibilities):
    # Remove illegal possibilities
    if wished_tendency:
        start = -1
    else:
        start = 0

    # Exclude where users don't give their first/last shift
    illegal_ids = []
    for user in users_more_days.keys():
        immuable_day = users_more_days[user][start]
        # Find each line where user is present
        user_found = all_possibilities[all_possibilities.isin([user]).any(axis=1)]
        # Isolate eache lines where immuable_day is not owner by the user
        illegal_ids.extend(user_found.loc[user_found[immuable_day].ne(user)].index.to_list())

    return illegal_ids


def remove_illegal_not_following(illegal_ids, users_more_days, all_possibilities):
    '''
    Exclude where users don't give following days
    '''
    date_range_serie = pd.Series(index=all_possibilities.columns)
    legal_possibilities = all_possibilities[~all_possibilities.index.isin(illegal_ids)]
    for line in legal_possibilities.index:
        user_found = legal_possibilities.loc[line].unique().tolist()
        for user in user_found:
            dates = users_more_days[user]
            date_range = pd.date_range(dates[0], dates[-1])
            user_occurr = legal_possibilities.loc[line][date_range].isin([user])
            line_keep_true = user_occurr[user_occurr.isin([True])]
            st = line_keep_true.index[0]
            end = line_keep_true.index[-1]
            incremented = date_range_serie.loc[st:end].index
            if not len(line_keep_true.index) == len(incremented):
                illegal_ids.append(line)

    return illegal_ids


def save_all_possibilities(request_id, req, all_possibilities, illegal_ids):
    '''
    Isn't possible to construct legal_possibilities with only all_possibilites and illegal_ids ?
    '''
    Request_tendency_possibility.objects.filter(request=request_id).delete()
    legal_possibilities = all_possibilities[~all_possibilities.index.isin(illegal_ids)]
    # Replace names with user's shift
    def new_possibilities(x, legality):
        poss = Request_tendency_possibility.objects.create(request=request_id, legal=legality)
        for a in x.index:
            shift = req.filter(giver_shifts__owner=x[a], giver_shifts__date=a).first().giver_shifts.get(date=a)
            poss.given_shifts.add(shift)
        poss.save()

    legal_possibilities = legal_possibilities[~legal_possibilities.index.isin(illegal_ids)]
    legal_possibilities.apply(new_possibilities, args=([True]), axis=1)
    illegal_possibilities = all_possibilities[all_possibilities.index.isin(illegal_ids)]
    illegal_possibilities.apply(new_possibilities, args=([False]), axis=1)
