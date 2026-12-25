from ai_model.real_detector import RealDetector

det = RealDetector.train()
det.save()
print("Modele sauvegarde: model_real.joblib")