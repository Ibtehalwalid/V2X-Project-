
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    roc_auc_score
)
from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.feature_selection import mutual_info_classif


# ==========================================
# 1. Project Paths
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

TRAIN_PATH = PROJECT_ROOT / "CSV" / "Train" / "train.csv"
VALIDATION_PATH = PROJECT_ROOT / "CSV" / "Validation" / "validation_15290.csv"
TEST_PATH = PROJECT_ROOT / "CSV" / "Test" / "Test_15,500 Messages.csv"


# ==========================================
# 2. Load Datasets
# ==========================================

train_df = pd.read_csv(TRAIN_PATH)
validation_df = pd.read_csv(VALIDATION_PATH)
test_df = pd.read_csv(TEST_PATH)


# ==========================================
# 3. Separate Features and Target
# ==========================================

TARGET_COLUMN = "attacker"

X_train = train_df.drop(columns=[TARGET_COLUMN])
y_train = train_df[TARGET_COLUMN]

X_validation = validation_df.drop(columns=[TARGET_COLUMN])
y_validation = validation_df[TARGET_COLUMN]

X_test = test_df.drop(columns=[TARGET_COLUMN])
y_test = test_df[TARGET_COLUMN]


# ==========================================
# 4. Exclude Unnecessary Columns
# ==========================================

DROP_COLUMNS = [
    "sender_id",
    "sender_alias",
    "messageID",
    "source_file",
    "receiver_pos_z",
    "receiver_pos_noise_z",
    "sender_pos_z",
    "sender_pos_noise_z"
]

X_train = X_train.drop(columns=DROP_COLUMNS)
X_validation = X_validation.drop(columns=DROP_COLUMNS)
X_test = X_test.drop(columns=DROP_COLUMNS)


# ==========================================
# Feature Extraction
# ==========================================

def extract_relative_features(X):

    X = X.copy()

    # Relative distance between receiver and sender
    dx = X["receiver_pos_x"] - X["sender_pos_x"]
    dy = X["receiver_pos_y"] - X["sender_pos_y"]

    X["relative_distance"] = np.sqrt(dx**2 + dy**2)

    # Absolute difference between speeds
    X["relative_speed"] = (
        X["receiver_spd"] - X["sender_spd"]
    ).abs()

    # Circular difference between headings
    X["relative_heading"] = np.abs(
        (X["receiver_hed"] - X["sender_hed"] + 180) % 360 - 180
    )

    return X


# Apply feature extraction to all datasets
X_train = extract_relative_features(X_train)
X_validation = extract_relative_features(X_validation)
X_test = extract_relative_features(X_test)


print("\n===== FEATURE EXTRACTION RESULTS =====")
print("New features added:")
print([
    "relative_distance",
    "relative_speed",
    "relative_heading"
])

print("Training:", X_train.shape)
print("Validation:", X_validation.shape)
print("Testing:", X_test.shape)


print("\n===== FEATURES AFTER EXCLUSION =====")
print("Training:", X_train.shape)
print("Validation:", X_validation.shape)
print("Testing:", X_test.shape)

print("\nRemaining columns:")
print(X_train.columns.tolist())


# ==========================================
# 5. Display Dataset Information
# ==========================================

print("\n===== DATASET SHAPES =====")
print("Training:", X_train.shape)
print("Validation:", X_validation.shape)
print("Testing:", X_test.shape)

print("\n===== TARGET DISTRIBUTION =====")
print("Training:\n", y_train.value_counts())
print("Validation:\n", y_validation.value_counts())
print("Testing:\n", y_test.value_counts())


# ==========================================
# 6. Exclude Raw Timestamps Temporarily
# ==========================================

TIME_COLUMNS = ["rcvTime", "sendTime"]

X_train = X_train.drop(columns=TIME_COLUMNS)
X_validation = X_validation.drop(columns=TIME_COLUMNS)
X_test = X_test.drop(columns=TIME_COLUMNS)


# ==========================================
# 7. Define Feature Types
# ==========================================

CATEGORICAL_FEATURES = [
    "receiver_driversProfile",
    "sender_driversProfile"
]

NUMERICAL_FEATURES = [
    col for col in X_train.columns
    if col not in CATEGORICAL_FEATURES
]


# ==========================================
# 8. Numerical Preprocessing
# ==========================================

numerical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler())
])


# ==========================================
# 9. Categorical Preprocessing
# ==========================================

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore"))
])


# ==========================================
# 10. Combine Preprocessing Pipelines
# ==========================================

preprocessor = ColumnTransformer(transformers=[
    ("num", numerical_pipeline, NUMERICAL_FEATURES),
    ("cat", categorical_pipeline, CATEGORICAL_FEATURES)
])


# ==========================================
# 11. Fit and Transform Datasets
# ==========================================

# Fit on training data only
X_train_processed = preprocessor.fit_transform(X_train)

# Transform validation and test data
X_validation_processed = preprocessor.transform(X_validation)
X_test_processed = preprocessor.transform(X_test)


# ==========================================
# 12. Display Preprocessing Results
# ==========================================

print("\n===== PREPROCESSING RESULTS =====")
print("Numerical features:", len(NUMERICAL_FEATURES))
print("Categorical features:", len(CATEGORICAL_FEATURES))

print("Processed Training:", X_train_processed.shape)
print("Processed Validation:", X_validation_processed.shape)
print("Processed Testing:", X_test_processed.shape)


# ==========================================
# 13. Display Processed Feature Names
# ==========================================

feature_names = preprocessor.get_feature_names_out()

print("\n===== PROCESSED FEATURE NAMES =====")

for index, name in enumerate(feature_names, start=1):
    print(f"{index}. {name}")

print("\nTotal processed features:", len(feature_names))


# ==========================================
# 14. Mutual Information Feature Selection
# ==========================================

# Define discrete and continuous features
discrete_mask = (
    [False] * len(NUMERICAL_FEATURES) +
    [True] * (len(feature_names) - len(NUMERICAL_FEATURES))
)

# Calculate Mutual Information using training data only
mi_scores = mutual_info_classif(
    X_train_processed,
    y_train,
    discrete_features=discrete_mask,
    random_state=42
)

# Create a ranking of features
feature_ranking = pd.DataFrame({
    "Feature": feature_names,
    "MI_Score": mi_scores
})

feature_ranking = feature_ranking.sort_values(
    by="MI_Score",
    ascending=False
)

# Display feature ranking
print("\n===== MUTUAL INFORMATION FEATURE RANKING =====")
print(feature_ranking.to_string(index=False))

print("\nTotal ranked features:", len(feature_ranking))


# ===== FEATURE SELECTION CANDIDATES =====

mi_results = pd.DataFrame({
    "Feature": feature_names,
    "MI_Score": mi_scores
}).sort_values(
    by="MI_Score",
    ascending=False
).reset_index(drop=True)

# Save complete feature ranking
output_path = Path(__file__).resolve().parent / "feature_selection_ranking.csv"
mi_results.to_csv(output_path, index=False)

print("\n===== FEATURE SELECTION CANDIDATES =====")

for k in [10, 15, 20, 30]:
    selected_features = mi_results.head(k)["Feature"].tolist()

    print(f"\nTop {k} Features:")
    for feature in selected_features:
        print(feature)

print(f"\nFeature ranking saved to: {output_path}")


# ==========================================
# 15. Correlation Analysis
# ==========================================

# Convert processed training data into a DataFrame
X_train_df = pd.DataFrame(
    X_train_processed,
    columns=feature_names
)

# Calculate correlation matrix using training data only
correlation_matrix = X_train_df.corr()

# Display correlation matrix
print("\n===== CORRELATION MATRIX =====")
print(correlation_matrix.round(3).to_string())

# Find highly correlated feature pairs
correlation_threshold = 0.90

high_correlations = []

for i in range(len(correlation_matrix.columns)):
    for j in range(i + 1, len(correlation_matrix.columns)):

        correlation_value = correlation_matrix.iloc[i, j]

        if abs(correlation_value) >= correlation_threshold:
            high_correlations.append({
                "Feature 1": correlation_matrix.columns[i],
                "Feature 2": correlation_matrix.columns[j],
                "Correlation": correlation_value
            })

# Display highly correlated pairs
print("\n===== HIGHLY CORRELATED FEATURES =====")

if high_correlations:
    correlation_df = pd.DataFrame(high_correlations)
    print(correlation_df.to_string(index=False))
else:
    print("No highly correlated feature pairs found.")

print("\nCorrelation threshold:", correlation_threshold)


# ==========================================
# 16. Feature Set Evaluation
# ==========================================

print("\n===== FEATURE SET EVALUATION =====")

# Define candidate feature sets
feature_sets = {
    "Top 10": mi_results.head(10)["Feature"].tolist(),
    "Top 15": mi_results.head(15)["Feature"].tolist(),
    "Top 20": mi_results.head(20)["Feature"].tolist(),
    "Top 30": mi_results.head(30)["Feature"].tolist()
}

evaluation_results = []

threshold_results = []
# Test each feature set using the same model settings
for set_name, selected_features in feature_sets.items():

    print(f"\nEvaluating {set_name}...")

    # Get column indices for selected features
    selected_indices = pd.Index(feature_names).get_indexer(
        selected_features
    )

    # Select features from processed datasets
    X_train_selected = X_train_processed[:, selected_indices]
    X_validation_selected = X_validation_processed[:, selected_indices]

    # Create baseline model
    model = RandomForestClassifier(
        n_estimators=200,
        random_state=42,
        n_jobs=-1
    )

# Train model
model.fit(X_train_selected, y_train)

# Predict validation data
y_pred = model.predict(X_validation_selected)
y_prob = model.predict_proba(X_validation_selected)[:, 1]

# ===== THRESHOLD EVALUATION =====

for threshold in [0.1, 0.2, 0.3, 0.4, 0.5]:

    y_threshold_pred = (y_prob >= threshold).astype(int)

    tn_t, fp_t, fn_t, tp_t = confusion_matrix(
        y_validation,
        y_threshold_pred,
        labels=[0, 1]
    ).ravel()

    threshold_results.append({
        "Feature Set": set_name,
        "Threshold": threshold,
        "Precision": precision_score(
            y_validation,
            y_threshold_pred,
            zero_division=0
        ),
        "Recall": recall_score(
            y_validation,
            y_threshold_pred,
            zero_division=0
        ),
        "F1-Score": f1_score(
            y_validation,
            y_threshold_pred,
            zero_division=0
        ),
        "FPR": fp_t / (fp_t + tn_t)
    })

    # Calculate confusion matrix
    tn, fp, fn, tp = confusion_matrix(
        y_validation,
        y_pred,
        labels=[0, 1]
    ).ravel()

    # Calculate evaluation metrics
    accuracy = accuracy_score(y_validation, y_pred)
    precision = precision_score(y_validation, y_pred, zero_division=0)
    recall = recall_score(y_validation, y_pred, zero_division=0)
    f1 = f1_score(y_validation, y_pred, zero_division=0)
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0
    roc_auc = roc_auc_score(y_validation, y_prob)

    # Save results
    evaluation_results.append({
        "Feature Set": set_name,
        "Number of Features": len(selected_features),
        "Accuracy": accuracy,
        "Precision": precision,
        "Recall": recall,
        "F1-Score": f1,
        "FPR": fpr,
        "ROC-AUC": roc_auc,
        "TN": tn,
        "FP": fp,
        "FN": fn,
        "TP": tp,
        "Predicted Sybil": int((y_pred == 1).sum())
    })

# Display comparison results
evaluation_df = pd.DataFrame(evaluation_results)

print("\n===== FEATURE SET COMPARISON =====")
print(evaluation_df.round(4).to_string(index=False))

# Save comparison results
evaluation_path = (
    Path(__file__).resolve().parent /
    "feature_set_evaluation.csv"
)

evaluation_df.to_csv(evaluation_path, index=False)

print(f"\nEvaluation results saved to: {evaluation_path}")
