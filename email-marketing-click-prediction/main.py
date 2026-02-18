import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline


class UserPredictor:
    def __init__(self):
        self.pipeline = Pipeline([
            ('scaler', StandardScaler()),
            ('classifier', LogisticRegression(max_iter=1000, random_state=42))
        ])
        self.xcols = None

    def extract_log_features(self, logs):
        if len(logs) == 0:
            return pd.DataFrame(
                columns=[
                    'user_id',
                    'total_seconds',
                    'num_visits',
                    'avg_seconds_per_visit',
                    'max_seconds_single_visit',
                    'laptop_visits',
                    'laptop_seconds',
                    'unique_pages',
                    'tech_page_visits',
                    'keyboard_visits',
                    'keyboard_seconds',
                ]
            )

        user_stats = logs.groupby('user_id')['seconds'].agg([
            ('total_seconds', 'sum'),
            ('num_visits', 'count'),
            ('avg_seconds_per_visit', 'mean'),
            ('max_seconds_single_visit', 'max')
        ]).reset_index()

        unique_pages = logs.groupby('user_id')['url'].nunique().reset_index()
        unique_pages.columns = ['user_id', 'unique_pages']
        user_stats = user_stats.merge(unique_pages, on='user_id', how='left')

        laptop_logs = logs[logs['url'].str.contains('laptop', case=False, na=False)]
        if len(laptop_logs) > 0:
            laptop_stats = laptop_logs.groupby('user_id')['seconds'].agg([
                ('laptop_visits', 'count'),
                ('laptop_seconds', 'sum')
            ]).reset_index()
            user_stats = user_stats.merge(laptop_stats, on='user_id', how='left')
        else:
            user_stats['laptop_visits'] = 0
            user_stats['laptop_seconds'] = 0

        keyboard_logs = logs[logs['url'].str.contains('keyboard', case=False, na=False)]
        if len(keyboard_logs) > 0:
            keyboard_stats = keyboard_logs.groupby('user_id')['seconds'].agg([
                ('keyboard_visits', 'count'),
                ('keyboard_seconds', 'sum')
            ]).reset_index()
            user_stats = user_stats.merge(keyboard_stats, on='user_id', how='left')
        else:
            user_stats['keyboard_visits'] = 0
            user_stats['keyboard_seconds'] = 0

        tech_logs = logs[logs['url'].str.contains('computer|desktop|tablet|tech|blender', case=False, na=False)]
        if len(tech_logs) > 0:
            tech_stats = tech_logs.groupby('user_id').size().reset_index()
            tech_stats.columns = ['user_id', 'tech_page_visits']
            user_stats = user_stats.merge(tech_stats, on='user_id', how='left')
        else:
            user_stats['tech_page_visits'] = 0

        user_stats = user_stats.fillna(0)
        return user_stats

    def prepare_features(self, users, logs):
        df = users.copy()

        badge_mapping = {'gold': 3, 'silver': 2, 'bronze': 1}
        df['badge_numeric'] = df['badge'].map(badge_mapping).fillna(0)

        log_features = self.extract_log_features(logs)

        if len(log_features) > 0:
            df = df.merge(log_features, on='user_id', how='left')
        else:
            df['total_seconds'] = 0
            df['num_visits'] = 0
            df['avg_seconds_per_visit'] = 0
            df['max_seconds_single_visit'] = 0
            df['laptop_visits'] = 0
            df['laptop_seconds'] = 0
            df['unique_pages'] = 0
            df['tech_page_visits'] = 0
            df['keyboard_visits'] = 0
            df['keyboard_seconds'] = 0

        log_cols = [
            'total_seconds',
            'num_visits',
            'avg_seconds_per_visit',
            'max_seconds_single_visit',
            'laptop_visits',
            'laptop_seconds',
            'unique_pages',
            'tech_page_visits',
            'keyboard_visits',
            'keyboard_seconds',
        ]
        for col in log_cols:
            if col in df.columns:
                df[col] = df[col].fillna(0)

        df['purchase_per_age'] = df['past_purchase_amt'] / (df['age'] + 1)
        df['laptop_engagement'] = df['laptop_visits'] * df['laptop_seconds']
        df['keyboard_engagement'] = df['keyboard_visits'] * df['keyboard_seconds']
        df['avg_time_per_page'] = df['total_seconds'] / (df['unique_pages'] + 1)
        df['has_laptop_visit'] = (df['laptop_visits'] > 0).astype(int)
        df['has_tech_visit'] = (df['tech_page_visits'] > 0).astype(int)

        return df

    def fit(self, train_users, train_logs, train_y):
        train_data = self.prepare_features(train_users, train_logs)

        self.xcols = [
            'past_purchase_amt',
            'age',
            'badge_numeric',
            'total_seconds',
            'num_visits',
            'avg_seconds_per_visit',
            'max_seconds_single_visit',
            'laptop_visits',
            'laptop_seconds',
            'unique_pages',
            'tech_page_visits',
            'keyboard_visits',
            'keyboard_seconds',
            'purchase_per_age',
            'laptop_engagement',
            'keyboard_engagement',
            'avg_time_per_page',
            'has_laptop_visit',
            'has_tech_visit',
        ]

        X_train = train_data[self.xcols]
        y_train = train_y['y']

        self.pipeline.fit(X_train, y_train)

    def predict(self, test_users, test_logs):
        test_data = self.prepare_features(test_users, test_logs)
        X_test = test_data[self.xcols]
        predictions = self.pipeline.predict(X_test)
        return predictions
