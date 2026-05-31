
import os

os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/matplotlib")
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.decomposition import PCA
from utils import FIG_DIR, PROCESSED_DIR, TABLE_DIR, ensure_project_dirs, read_csv_required, require_columns, save_csv

ensure_project_dirs()

parcel = read_csv_required(PROCESSED_DIR / "parcel_final.csv")
require_columns(parcel, ["연면적", "건물연식", "건물동수", "mainUse"], "parcel_final.csv")

for forbidden in ["EUI", "EUI_elec_kWh_m2", "EUI_total_TOE_m2", "annual_electric_kWh", "총에너지_TOE"]:
    if forbidden in parcel.columns:
        print(f"군집 입력 제외 확인: {forbidden}")

df = pd.get_dummies(parcel, columns=["mainUse"], dummy_na=False)

cluster_features_base = ["연면적", "건물연식", "건물동수"]
use_cols = [c for c in df.columns if c.startswith("mainUse_")]
cluster_features = cluster_features_base + use_cols

for c in cluster_features_base:
    df[c] = pd.to_numeric(df[c], errors="coerce")

df = df.dropna(subset=cluster_features_base).copy()
if len(df) < 3:
    raise ValueError("At least 3 valid parcels are required for clustering.")

X = df[cluster_features].astype(float)

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

max_k = min(10, len(df) - 1)
K_range = range(2, max_k + 1)
inertia = []
silhouette_scores = []

for k in K_range:
    km = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = km.fit_predict(X_scaled)
    inertia.append(km.inertia_)
    silhouette_scores.append(silhouette_score(X_scaled, labels))

plt.figure(figsize=(6,4))
plt.plot(list(K_range), inertia, marker="o")
plt.title("Elbow Method")
plt.xlabel("K")
plt.ylabel("Inertia")
plt.grid()
plt.savefig(FIG_DIR / "elbow_method.png", bbox_inches="tight")
plt.close()

plt.figure(figsize=(6,4))
plt.plot(list(K_range), silhouette_scores, marker="o")
plt.title("Silhouette Score")
plt.xlabel("K")
plt.ylabel("Score")
plt.grid()
plt.savefig(FIG_DIR / "silhouette_score.png", bbox_inches="tight")
plt.close()

# 기본값: silhouette 최고값
best_k = list(K_range)[silhouette_scores.index(max(silhouette_scores))]
print("Best K:", best_k)

km = KMeans(n_clusters=best_k, random_state=42, n_init=10)
df["cluster"] = km.fit_predict(X_scaled)

clustered = parcel.loc[df.index].copy()
clustered["cluster"] = df["cluster"].values
save_csv(clustered, PROCESSED_DIR / "clustered_buildings.csv")

profile = clustered.groupby("cluster").agg({
    "연면적": ["mean", "median", "count"],
    "건물연식": ["mean", "median"],
    "건물동수": ["mean", "median"]
})
profile.to_csv(TABLE_DIR / "cluster_profile.csv", encoding="utf-8-sig")

use_profile = (
    clustered.groupby(["cluster", "mainUse"])
    .size()
    .rename("count")
    .reset_index()
    .sort_values(["cluster", "count"], ascending=[True, False])
)
save_csv(use_profile, TABLE_DIR / "cluster_use_profile.csv")

pca = PCA(n_components=2, random_state=42)
pca_xy = pca.fit_transform(X_scaled)
plot_df = clustered.copy()
plot_df["PC1"] = pca_xy[:, 0]
plot_df["PC2"] = pca_xy[:, 1]

plt.figure(figsize=(7, 5))
sns.scatterplot(data=plot_df, x="PC1", y="PC2", hue="cluster", palette="tab10", s=45)
plt.title("Cluster Distribution by Building Features")
plt.xlabel("PC1")
plt.ylabel("PC2")
plt.grid(alpha=0.3)
plt.savefig(FIG_DIR / "cluster_distribution.png", bbox_inches="tight", dpi=150)
plt.close()

print(clustered["cluster"].value_counts())
