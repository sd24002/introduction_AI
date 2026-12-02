import streamlit as st
import torch
import torch.nn.functional as F
from torchvision import models
from PIL import Image
import pandas as pd

st.set_page_config(
    page_title="ResNet18 Image Classifier (CPU)",
    layout="wide",
)

DEVICE = torch.device("cpu")

@st.cache_resource(show_spinner="Loading ResNet18 model...")
def load_model():
    weights = models.ResNet18_Weights.IMAGENET1K_V1   
    model = models.resnet18(weights=weights)
    model.to(DEVICE)
    model.eval()                                       
    preprocess = weights.transforms()                  
    categories = weights.meta["categories"]            
    return model, preprocess, categories


model, preprocess, categories = load_model()

def classify(image):
    tensor = preprocess(image).unsqueeze(0).to(DEVICE)  

    trace = [("input tensor", tuple(tensor.shape))]
    hooks = []
    for name, module in model.named_children():
        hooks.append(
            module.register_forward_hook(
                lambda m, i, o, n=name: trace.append((n, tuple(o.shape)))
            )
        )

    with torch.no_grad():                                
        logits = model(tensor)                          

    for h in hooks:
        h.remove()

    probs = F.softmax(logits[0], dim=0)                  
    top_p, top_i = torch.topk(probs, 5)                  

    df = pd.DataFrame(
        {
            "Rank": range(1, 6),
            "Class": [categories[i] for i in top_i.tolist()],
            "Probability (%)": [round(p * 100, 2) for p in top_p.tolist()],
        }
    )
    return df, trace


def confidence_level(p):
    """Simple label for the top-1 probability (our own thresholds)."""
    if p >= 70:
        return "High"
    if p >= 40:
        return "Medium"
    return "Low"

st.title("Image Classification with ResNet18 (CPU only)")
st.write(
    "Upload JPG or PNG images. The model (ResNet18, pre-trained on ImageNet-1K) "
    "predicts the top-5 classes out of 1000 and shows their probabilities."
)

with st.sidebar:
    st.header("About this app")
    st.write("Model: ResNet18 (11.7 million parameters)")
    st.write("Device: CPU")
    st.write("Classes: 1000 (ImageNet-1K)")
    st.write("Preprocessing: resize 256, centre crop 224, normalise")
    st.caption("BSD3513 Lab Report 5")

files = st.file_uploader(
    "Choose image file(s)",
    type=["jpg", "jpeg", "png"],
    accept_multiple_files=True,
)

if not files:
    st.info("Upload at least one image to start.")

for f in files:
    image = Image.open(f).convert("RGB")                
    df, trace = classify(image)

    st.divider()
    st.subheader(f.name)
    left, right = st.columns([1, 2])

    with left:
        st.image(image, caption=f"{image.width} x {image.height} pixels")

    with right:
        top1 = df.iloc[0]
        st.metric("Top-1 prediction", top1["Class"])
        st.write(
            f'Probability: **{top1["Probability (%)"]}%**  |  '
            f'Confidence level: **{confidence_level(top1["Probability (%)"])}**'
        )
        st.dataframe(df, hide_index=True)

        st.bar_chart(df.set_index("Class")["Probability (%)"])

        with st.expander("Process path (tensor shape after each block)"):
            st.dataframe(
                pd.DataFrame(trace, columns=["Block", "Output shape"]),
                hide_index=True,
            )