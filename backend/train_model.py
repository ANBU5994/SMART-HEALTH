import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.ensemble import RandomForestRegressor
import joblib

# Load the dataset
# Update the path if needed
excel_path = "D:\\MP 1\\MODEL 1\\DIABETES.xlsx"
diabetes_dataset = pd.read_excel(excel_path)

# Print the first 5 rows of the dataset
print(diabetes_dataset.head())
# Number of rows and columns in this dataset
print(diabetes_dataset.shape)

# Getting the statistical measures of the data
print(diabetes_dataset.describe())

# Assuming 'GlucoseLevel' is the target variable
X = diabetes_dataset.drop(columns='GlucoseLevel', axis=1)
Y = diabetes_dataset['GlucoseLevel']

# Data Standardization
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# Train Test Split
X_train, X_test, Y_train, Y_test = train_test_split(X_scaled, Y, test_size=0.2, random_state=2)
print(X.shape, X_train.shape, X_test.shape)

# Training the Model using RandomForestRegressor
regressor = RandomForestRegressor(random_state=2)
regressor.fit(X_train, Y_train)

# Model Evaluation
X_train_prediction = regressor.predict(X_train)
train_mse = mean_squared_error(Y_train, X_train_prediction)
train_r2 = r2_score(Y_train, X_train_prediction)
print(f'MSE on the training data: {train_mse}')
print(f'R^2 score on the training data: {train_r2}')

X_test_prediction = regressor.predict(X_test)
test_mse = mean_squared_error(Y_test, X_test_prediction)
test_r2 = r2_score(Y_test, X_test_prediction)
print(f'MSE on the test data: {test_mse}')
print(f'R^2 score on the test data: {test_r2}')

# Save the trained model and scaler
joblib.dump(regressor, 'random_forest_model.pkl')
joblib.dump(scaler, 'scaler.pkl')
print('Model and scaler saved as random_forest_model.pkl and scaler.pkl')
