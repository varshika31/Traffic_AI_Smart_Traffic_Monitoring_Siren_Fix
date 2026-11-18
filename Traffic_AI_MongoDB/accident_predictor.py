"""
AI-Powered Smart Traffic Monitoring and Accident Prediction System
Accident Risk Prediction Engine: Rule-Based Expert Model & Native Decision Tree Regressor
Author: Project Author
"""

import os
import math
import numpy as np

class NativeDecisionTreeRegressor:
    """
    Lightweight, fast Decision Tree Regressor implemented in pure NumPy.
    Guarantees instant training, zero external C-library deadlocks, and deterministic inference.
    """
    def __init__(self, max_depth=5, min_samples_split=5):
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.tree = None

    def fit(self, X, y):
        self.tree = self._build_tree(X, y, depth=0)
        return self

    def _build_tree(self, X, y, depth):
        n_samples, n_features = X.shape
        if depth >= self.max_depth or n_samples < self.min_samples_split or len(np.unique(y)) == 1:
            return {'leaf': True, 'val': float(np.mean(y))}

        best_feat, best_thresh, best_var_red = None, None, -1
        current_var = np.var(y)

        # Greedy split search
        for feat in range(n_features):
            thresholds = np.unique(X[:, feat])
            if len(thresholds) > 10:
                thresholds = np.percentile(thresholds, [20, 40, 60, 80])
            for thresh in thresholds:
                left_mask = X[:, feat] <= thresh
                right_mask = ~left_mask
                if np.sum(left_mask) == 0 or np.sum(right_mask) == 0:
                    continue
                var_l = np.var(y[left_mask])
                var_r = np.var(y[right_mask])
                p_l = np.mean(left_mask)
                var_red = current_var - (p_l * var_l + (1 - p_l) * var_r)
                if var_red > best_var_red:
                    best_var_red = var_red
                    best_feat = feat
                    best_thresh = thresh

        if best_feat is None or best_var_red <= 0.001:
            return {'leaf': True, 'val': float(np.mean(y))}

        left_mask = X[:, best_feat] <= best_thresh
        left_subtree = self._build_tree(X[left_mask], y[left_mask], depth + 1)
        right_subtree = self._build_tree(X[~left_mask], y[~left_mask], depth + 1)

        return {
            'leaf': False,
            'feature': best_feat,
            'threshold': best_thresh,
            'left': left_subtree,
            'right': right_subtree
        }

    def predict(self, X):
        return np.array([self._predict_one(self.tree, row) for row in X])

    def _predict_one(self, node, x):
        if node['leaf']:
            return node['val']
        if x[node['feature']] <= node['threshold']:
            return self._predict_one(node['left'], x)
        else:
            return self._predict_one(node['right'], x)


class AccidentRiskPredictor:
    """
    AI-Powered Accident Risk Prediction Engine.
    
    Supports:
    1. Transparent Rule-Based Expert System (Prototype Baseline)
       - Explainable parameter contributions
       - Compound hazard physics (e.g. wet road + high speed = hydroplaning)
    2. Trained Machine Learning Model (Decision Tree Ensemble)
       - Trained on multi-variate road hazard scenarios
    """

    def __init__(self):
        self.ml_model = None
        self._init_ml_model()

    def _init_ml_model(self):
        """Train a lightweight ML model on calibrated hazard combinations."""
        np.random.seed(42)
        X = []
        y = []

        weather_map = {'Clear': 0, 'Rain': 1, 'Fog': 2, 'Heavy rain': 3}
        road_map = {'Normal': 0, 'Wet': 1, 'Damaged': 2, 'Potholes': 3}

        for _ in range(300):
            d_val = float(np.random.uniform(5, 95))
            spd = float(np.random.uniform(20, 130))
            vis = float(np.random.uniform(10, 100))
            w_idx = int(np.random.randint(0, 4))
            r_idx = int(np.random.randint(0, 4))

            w_name = list(weather_map.keys())[w_idx]
            r_name = list(road_map.keys())[r_idx]

            res = self.predict_rule_based(
                density_input=d_val,
                speed_kmh=spd,
                visibility_input=vis,
                weather=w_name,
                road_condition=r_name,
                location_name='Calibration Point'
            )
            noisy_score = float(np.clip(res['risk_score'] + np.random.normal(0, 1.5), 0.0, 100.0))

            X.append([d_val, spd, vis, w_idx, r_idx])
            y.append(noisy_score)

        X = np.array(X)
        y = np.array(y)

        self.ml_model = NativeDecisionTreeRegressor(max_depth=5, min_samples_split=6)
        self.ml_model.fit(X, y)

    def normalize_density(self, density_input):
        """Convert categorical or numerical density to a normalized 0-100 score."""
        if isinstance(density_input, (int, float)):
            return min(100.0, max(0.0, float(density_input)))
        d_str = str(density_input).strip().lower()
        if 'high' in d_str:
            return 85.0
        elif 'med' in d_str:
            return 50.0
        else:
            return 18.0

    def normalize_visibility(self, visibility_input):
        """Convert categorical or percentage visibility into visibility score (100 = perfect, 0 = blind)."""
        if isinstance(visibility_input, (int, float)):
            return min(100.0, max(0.0, float(visibility_input)))
        v_str = str(visibility_input).strip().lower()
        if 'obstruct' in v_str or 'poor' in v_str or 'fog' in v_str or 'low' in v_str:
            return 25.0
        elif 'mod' in v_str:
            return 60.0
        else:
            return 95.0

    def predict_rule_based(self, density_input, speed_kmh, visibility_input, weather, road_condition, location_name='Segment A'):
        """
        Transparent rule-based risk prediction with explainable parameter contributions.
        """
        # 1. Density Score (0 - 100)
        density_val = self.normalize_density(density_input)
        density_risk = density_val

        # 2. Speed Score (0 - 100)
        spd = max(0.0, float(speed_kmh))
        if spd <= 40:
            speed_risk = (spd / 40.0) * 20.0
        elif spd <= 65:
            speed_risk = 20.0 + ((spd - 40.0) / 25.0) * 30.0
        elif spd <= 85:
            speed_risk = 50.0 + ((spd - 65.0) / 20.0) * 30.0
        else:
            speed_risk = 80.0 + min(20.0, ((spd - 85.0) / 35.0) * 20.0)

        # 3. Visibility Risk (0 - 100)
        vis_val = self.normalize_visibility(visibility_input)
        visibility_risk = (100.0 - vis_val)

        # 4. Weather Risk (0 - 100)
        w_clean = str(weather).strip().lower()
        if 'heavy' in w_clean:
            weather_risk = 90.0
        elif 'fog' in w_clean:
            weather_risk = 75.0
        elif 'rain' in w_clean:
            weather_risk = 50.0
        else:
            weather_risk = 10.0

        # 5. Road Condition Risk (0 - 100)
        r_clean = str(road_condition).strip().lower()
        if 'pothole' in r_clean or 'hazard' in r_clean:
            road_risk = 85.0
        elif 'damaged' in r_clean:
            road_risk = 70.0
        elif 'wet' in r_clean:
            road_risk = 50.0
        else:
            road_risk = 10.0

        # Parameter Weights
        W_DENSITY = 0.25
        W_SPEED = 0.25
        W_VISIBILITY = 0.15
        W_WEATHER = 0.20
        W_ROAD = 0.15

        base_score = (
            (W_DENSITY * density_risk) +
            (W_SPEED * speed_risk) +
            (W_VISIBILITY * visibility_risk) +
            (W_WEATHER * weather_risk) +
            (W_ROAD * road_risk)
        )

        # Compound Multipliers (Real-World Physics)
        multiplier = 1.0
        warnings = []
        recommendations = []

        is_wet = ('wet' in r_clean) or ('rain' in w_clean) or ('heavy' in w_clean)
        if is_wet and spd > 65.0:
            multiplier += 0.22
            warnings.append("High hydroplaning hazard: Vehicles traveling above safe wet-pavement braking threshold.")
            recommendations.append("Reduce speed limit to 45 km/h on electronic overhead display boards.")

        if (vis_val < 50.0 or 'fog' in w_clean) and (spd > 55.0 or density_val > 60.0):
            multiplier += 0.18
            warnings.append("Critical sight distance hazard: Stopping sight distance exceeds driver visual range.")
            recommendations.append("Activate roadway fog beacons, anti-glare illumination, and automated queue warnings.")

        if ('damage' in r_clean or 'pothole' in r_clean) and density_val > 50.0:
            multiplier += 0.15
            warnings.append("Evasive swerving risk: High vehicle density near road surface hazards.")
            recommendations.append("Dispatch road maintenance crew and deploy lane diversion signage.")

        if density_val >= 75.0:
            warnings.append("Severe traffic congestion detected: Elevated risk of rear-end chain collisions.")
            recommendations.append("Adjust smart traffic signal cycle times and notify upstream highway patrol.")

        # Calculate Final Risk Score
        final_risk = min(100.0, max(5.0, base_score * multiplier))
        final_risk = round(final_risk, 1)

        # Categorize
        if final_risk < 40.0:
            risk_level = "LOW"
            level_label = "Low Risk"
            badge_color = "#10b981"
            if not warnings:
                warnings.append("Current prototype risk indicators are within the low range.")
            if not recommendations:
                recommendations.append("Maintain routine surveillance and standard speed limits.")
        elif final_risk < 70.0:
            risk_level = "MEDIUM"
            level_label = "Medium Risk"
            badge_color = "#f59e0b"
            if not warnings:
                warnings.append("Moderate risk detected due to sub-optimal road or visibility conditions.")
            if not recommendations:
                recommendations.append("Issue automated advisory warnings on digital road signage.")
        else:
            risk_level = "HIGH"
            level_label = "High Risk"
            badge_color = "#ef4444"
            if not warnings:
                warnings.append("High prototype traffic-risk index detected across multiple input parameters.")
            if not recommendations:
                recommendations.append("Urgent intervention required: Enforce speed reduction and dispatch emergency response.")

        # Breakdown Contribution
        contributions = {
            'traffic_density': {
                'value': f"{density_val:.0f}% ({'High' if density_val > 70 else 'Medium' if density_val > 35 else 'Low'})",
                'risk_contribution': round(W_DENSITY * density_risk * (final_risk / max(1.0, base_score)), 1),
                'weight': '25%'
            },
            'vehicle_speed': {
                'value': f"{spd:.1f} km/h (Estimated via Tracking)",
                'risk_contribution': round(W_SPEED * speed_risk * (final_risk / max(1.0, base_score)), 1),
                'weight': '25%'
            },
            'road_visibility': {
                'value': f"{vis_val:.0f}% ({'Obstructed' if vis_val < 50 else 'Moderate' if vis_val < 80 else 'Clear'})",
                'risk_contribution': round(W_VISIBILITY * visibility_risk * (final_risk / max(1.0, base_score)), 1),
                'weight': '15%'
            },
            'weather_condition': {
                'value': str(weather).title(),
                'risk_contribution': round(W_WEATHER * weather_risk * (final_risk / max(1.0, base_score)), 1),
                'weight': '20%'
            },
            'road_condition': {
                'value': str(road_condition).title(),
                'risk_contribution': round(W_ROAD * road_risk * (final_risk / max(1.0, base_score)), 1),
                'weight': '15%'
            }
        }

        factors_list = []
        if density_val >= 60.0:
            factors_list.append(f"High traffic density ({density_val:.0f}%)")
        if spd >= 70.0:
            factors_list.append(f"Elevated vehicle speed ({spd:.0f} km/h)")
        if vis_val < 65.0:
            factors_list.append("Obstructed road visibility")
        if 'rain' in w_clean or 'fog' in w_clean:
            factors_list.append(f"Adverse weather ({weather})")
        if 'wet' in r_clean or 'damage' in r_clean or 'pothole' in r_clean:
            factors_list.append(f"Hazardous road condition ({road_condition})")

        if not factors_list:
            factors_list.append("Optimal road and weather conditions")

        return {
            'risk_score': final_risk,
            'risk_level': risk_level,
            'level_label': level_label,
            'badge_color': badge_color,
            'model_type': 'Rule-Based Expert System (Calibrated Prototype)',
            'is_ml': False,
            'location_name': location_name,
            'contributions': contributions,
            'factors_list': factors_list,
            'warnings': warnings,
            'recommendations': recommendations,
            'suggested_action': " ".join(recommendations[:2]),
            'speed_note': 'Vehicle speed is estimated via multi-frame object tracking and lane calibration.'
        }

    def predict_ml(self, density_input, speed_kmh, visibility_input, weather, road_condition, location_name='Segment A'):
        """Predict using the trained Machine Learning Model."""
        if self.ml_model is None:
            return self.predict_rule_based(density_input, speed_kmh, visibility_input, weather, road_condition, location_name)

        weather_map = {'clear': 0, 'rain': 1, 'fog': 2, 'heavy rain': 3}
        d_val = self.normalize_density(density_input)
        spd = max(0.0, float(speed_kmh))
        vis_val = self.normalize_visibility(visibility_input)

        w_idx = weather_map.get(str(weather).strip().lower(), 0)
        r_str = str(road_condition).strip().lower()
        r_idx = 3 if ('pothole' in r_str or 'hazard' in r_str) else 2 if 'damage' in r_str else 1 if 'wet' in r_str else 0

        features = np.array([[d_val, spd, vis_val, w_idx, r_idx]])
        pred_score = float(self.ml_model.predict(features)[0])
        pred_score = round(min(100.0, max(5.0, pred_score)), 1)

        res = self.predict_rule_based(density_input, speed_kmh, visibility_input, weather, road_condition, location_name)
        res['risk_score'] = pred_score
        res['model_type'] = 'Trained Decision Tree Regressor (ML Model)'
        res['is_ml'] = True

        if pred_score < 40.0:
            res['risk_level'] = "LOW"
            res['level_label'] = "Low Risk"
            res['badge_color'] = "#10b981"
        elif pred_score < 70.0:
            res['risk_level'] = "MEDIUM"
            res['level_label'] = "Medium Risk"
            res['badge_color'] = "#f59e0b"
        else:
            res['risk_level'] = "HIGH"
            res['level_label'] = "High Risk"
            res['badge_color'] = "#ef4444"

        return res

predictor = AccidentRiskPredictor()
