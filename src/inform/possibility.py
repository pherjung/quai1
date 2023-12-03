import pandas as pd
import numpy as np
import logging
from exchange.models import Request_tendency, Request_tendency_possibility



logger = logging.getLogger(__name__)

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
    users = accepted_requests.values_list('donor', flat=True)
    multi_index = pd.MultiIndex.from_arrays([numbers, users], names=('index', 'donors'))
    df = pd.DataFrame(columns=date_range, index=multi_index)
    # users_more_days should be constructed outside this function
    users_more_days = {key: [] for key in users.distinct()}
    for pos, acc in enumerate(accepted_requests):
        user_date_range = pd.date_range(acc.start_date, acc.end_date)
        values_raw = df.columns.isin(user_date_range)
        # Keep only users swaping more than 1 day
        if np.count_nonzero(values_raw == True) > 1:
            users_more_days[acc.donor.id].append(user_date_range.to_list())

        values = list(map(lambda x: acc.donor.id if x else False, values_raw))
        df.iloc[pos] = values

    # Remove all users giving only one day
    users_more_days = {key: value for key, value in users_more_days.items() if value}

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
    start = 0 if wished_tendency else -1
    # Exclude where users don't give their first/last shift
    illegal_ids = []
    for user in users_more_days.keys():
        for dates in users_more_days[user]:
            immuable_day = dates[start]
            date_range = pd.date_range(dates[0], dates[-1])
            # Find each line where user is present
            user_found = all_possibilities.loc[:, date_range]
            user_fnd = user_found[user_found.isin([user]).any(axis=1)]
            # Isolate each lines where immuable_day is not owner by the user
            illegal_ids.extend(user_fnd.loc[user_fnd[immuable_day].ne(user)].index.to_list())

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
            # In case an user gives only 1 day, he will not appear in the dict
            if not users_more_days.get(user):
                continue

            dates = users_more_days[user]
            for user_range in dates:
                date_range = pd.date_range(user_range[0], user_range[-1])
                user_occurr = legal_possibilities.loc[line][date_range].isin([user])
                line_keep_true = user_occurr[user_occurr.isin([True])]
                # If empty, means user doesn't appear at all
                if not line_keep_true.any():
                    continue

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
    logger.info("For %s, save all these possibilities: %s", request_id.user, legal_possibilities)
    # Replace names with user's shift
    def new_possibilities(x, legality):
        poss = Request_tendency_possibility.objects.create(request=request_id, legal=legality)
        for a in x.index:
            shift = req.filter(donor=x[a], giver_shifts__date=a).first().giver_shifts.get(date=a)
            poss.given_shifts.add(shift)
        poss.save()

    legal_possibilities = legal_possibilities[~legal_possibilities.index.isin(illegal_ids)]
    legal_possibilities.apply(new_possibilities, args=([True]), axis=1)
    illegal_possibilities = all_possibilities[all_possibilities.index.isin(illegal_ids)]
    if not illegal_possibilities.empty:
        illegal_possibilities.apply(new_possibilities, args=([False]), axis=1)
        logger.info("For %s, save all illegal possibilities: %s", request_id.user,
                                                                  illegal_possibilities)
