"""Entity classes: they only hold data."""


class CloudAccount:
    def __init__(self, account_name, provider, account_id=None):
        self._account_name = account_name
        self._provider = provider
        self._account_id = account_id

    @property
    def account_name(self):
        return self._account_name

    @property
    def provider(self):
        return self._provider

    @property
    def account_id(self):
        return self._account_id


class Team:
    def __init__(self, team_name, owner_name, team_id=None):
        self._team_name = team_name
        self._owner_name = owner_name
        self._team_id = team_id

    @property
    def team_name(self):
        return self._team_name

    @property
    def owner_name(self):
        return self._owner_name

    @property
    def team_id(self):
        return self._team_id


class Resource:
    def __init__(self, account_id, resource_name, resource_type, resource_id=None):
        self._account_id = account_id
        self._resource_name = resource_name
        self._resource_type = resource_type
        self._resource_id = resource_id

    @property
    def account_id(self):
        return self._account_id

    @property
    def resource_name(self):
        return self._resource_name

    @property
    def resource_type(self):
        return self._resource_type

    @property
    def resource_id(self):
        return self._resource_id


class Tag:
    def __init__(self, tag_key, tag_value, team_id, tag_id=None):
        self._tag_key = tag_key
        self._tag_value = tag_value
        self._team_id = team_id
        self._tag_id = tag_id

    @property
    def tag_key(self):
        return self._tag_key

    @property
    def tag_value(self):
        return self._tag_value

    @property
    def team_id(self):
        return self._team_id

    @property
    def tag_id(self):
        return self._tag_id


class CostRecord:
    def __init__(self, resource_id, cost_date, amount, utilisation, cost_id=None):
        self._resource_id = resource_id
        self._cost_date = cost_date
        self._amount = amount
        self._utilisation = utilisation
        self._cost_id = cost_id

    @property
    def resource_id(self):
        return self._resource_id

    @property
    def cost_date(self):
        return self._cost_date

    @property
    def amount(self):
        return self._amount

    @property
    def utilisation(self):
        return self._utilisation

    @property
    def cost_id(self):
        return self._cost_id


class Budget:
    def __init__(self, team_id, month, amount, budget_id=None):
        self._team_id = team_id
        self._month = month
        self._amount = amount
        self._budget_id = budget_id

    @property
    def team_id(self):
        return self._team_id

    @property
    def month(self):
        return self._month

    @property
    def amount(self):
        return self._amount

    @property
    def budget_id(self):
        return self._budget_id


class Alert:
    def __init__(self, budget_id, threshold, alert_id=None):
        self._budget_id = budget_id
        self._threshold = threshold
        self._alert_id = alert_id

    @property
    def budget_id(self):
        return self._budget_id

    @property
    def threshold(self):
        return self._threshold

    @property
    def alert_id(self):
        return self._alert_id


class Recommendation:
    def __init__(self, resource_id, description, estimated_saving, status, recommendation_id=None):
        self._resource_id = resource_id
        self._description = description
        self._estimated_saving = estimated_saving
        self._status = status
        self._recommendation_id = recommendation_id

    @property
    def resource_id(self):
        return self._resource_id

    @property
    def description(self):
        return self._description

    @property
    def estimated_saving(self):
        return self._estimated_saving

    @property
    def status(self):
        return self._status

    @property
    def recommendation_id(self):
        return self._recommendation_id