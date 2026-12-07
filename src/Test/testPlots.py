import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


# easy but bad looking result
def base(a, b):
    adjusted = []
    for i in range(len(a)):
        p1, p2 = a[i], b[i]
        if not np.isnan(p1):
            adjusted.append(p1)
        else:
            adjusted.append(p2)

    return adjusted


# better but different behaviour for swapping from higher to lower prio + gradient might be relevant.
# knowledge of measurements range (min/max values) could improve result
def stay(a, b):
    adjusted = []
    stay_p1 = False
    stay_p2 = False
    for i in range(len(a)):
        p1, p2 = a[i], b[i]
        if np.isnan(p1) and np.isnan(p2):
            adjusted.append(np.nan)
            stay_p1 = False
            stay_p2 = False
        elif not np.isnan(p1):
            if stay_p2 and p1 > stay_p2:
                adjusted.append(stay_p2)
            else:
                adjusted.append(p1)
                stay_p1 = p1
                stay_p2 = False
        else:
            if stay_p1 and p2 < stay_p1:
                adjusted.append(stay_p1)
            else:
                adjusted.append(p2)
                stay_p1 = False
                stay_p2 = p2

    return adjusted


def gradual(a, b):
    adjusted = []
    gap_1 = False
    gap_2 = False
    last_p1 = False
    for i in range(len(a)):
        p1, p2 = a[i], b[i]
        if np.isnan(p1) or np.isnan(p2):
            gap_1 = False

        if not np.isnan(p1):
            last_p1 = p1
            gap_2 = False
            if gap_1:
                new_gap = abs(p1 - p2)
                ratio = new_gap / gap_1
                if ratio < 0.1 or p1 <= p2:
                    adjusted.append(p1)
                    gap_1 = False
                elif ratio > 1:
                    new_ratio = 1 / ratio
                    adjusted.append(p1*(1-new_ratio) + p2*new_ratio)
                else:
                    adjusted.append(p1*(1-ratio) + p2*ratio)
            else:
                if not np.isnan(p2) and p1 > p2:
                    gap_1 = abs(p1 - p2)
                    adjusted.append(p2)
                else:
                    adjusted.append(p1)
        else:
            if gap_2:
                new_gap = abs(last_p1 - p2)
                ratio = new_gap / gap_2
                if ratio < 0.1:
                    adjusted.append(p2)
                    gap_2 = False
                    last_p1 = False
                elif ratio > 1:
                    adjusted.append(last_p1)
                else:
                    adjusted.append(last_p1*ratio + p2*(1-ratio))
            elif last_p1:
                gap_2 = abs(last_p1 - p2)
                adjusted.append(last_p1)
            else:
                adjusted.append(p2)

    return adjusted


def progressive(a, b):
    adjusted = []
    progress = 1
    last_p1 = False
    for i in range(len(a)):
        p1, p2 = a[i], b[i]
        if not np.isnan(p1):
            last_p1 = p1
            if progress >= 1:
                adjusted.append(p1)
            elif not np.isnan(p2):
                progress += .1
                adjusted.append(p1*progress + p2*(1-progress))
            else:
                progress += .1
                adjusted.append(p1)
        elif not np.isnan(p2):
            if progress <= 0:
                adjusted.append(p2)
            elif last_p1:
                progress -= 0.1
                adjusted.append(last_p1*progress + p2*(1-progress))
            else:
                progress -= .1
                adjusted.append(p2)
        else:
            progress = 1
            adjusted.append(np.nan)

    return adjusted


def predictive(a, b, flattening=0.9):
    adjusted = []
    m1, m2 = False, False
    last_p1, last_p2 = False, False
    current = np.nan
    for i in range(len(a)):
        p1, p2 = a[i], b[i]
        if not np.isnan(p1):
            if m2 is not False:
                m2 *= flattening
                current += m2
                if current > p1:
                    current = p1
                    m2 = False
            else:
                current = p1

            if last_p1:
                m1 = p1 - last_p1
            last_p1 = p1

        elif not np.isnan(p2):
            if m1 is not False:
                m1 *= flattening
                current += m1
                if current < p2:
                    current = p2
                    m1 = False
            else:
                current = p2

            if last_p2:
                m2 = p2 - last_p2
            last_p2 = p2
        else:
            m1, m2 = False, False
            last_p1, last_p2 = False, False
            current = np.nan

        adjusted.append(current)

    return adjusted


USE_CSV = False

if USE_CSV:
    df = pd.read_csv("PPMS-PT1000-ROX.csv")
    x = list(df["Time since start (s)"])
    y1 = list(df["Thermometer Temperature"])
    y2 = list(df["PT1000 Temperature"])
else:
    x = list(range(130))
    y1 = [np.nan] * 30 + list(range(30, 0, -1)) + [1] * 10 + list(range(1, 31)) + [np.nan] * 30
    y2 = [i*0.5 for i in range(70, 9, -1)] + [np.nan] * 10 + [i*0.5 for i in range(10, 69)]
print(len(y1))
print(len(y2))
print(y1)
print(y2)

plt.style.use("seaborn-v0_8-whitegrid")

plt.subplot(2, 3, 1)
plt.title("input")
plt.plot(x, y1)
plt.plot(x, y2)
plt.legend(["prio 1", "prio 2"])

plt.subplot(2, 3, 2)
plt.title("base")
plt.plot(x, y1)
plt.plot(x, y2)
plt.plot(x, base(y1, y2))
plt.legend(["prio 1", "prio 2", "base"])

plt.subplot(2, 3, 3)
plt.title("stay")
plt.plot(x, y1)
plt.plot(x, y2)
plt.plot(x, stay(y1, y2))
plt.legend(["prio 1", "prio 2", "stay"])

plt.subplot(2, 3, 4)
plt.title("gradual")
plt.plot(x, y1)
plt.plot(x, y2)
plt.plot(x, gradual(y1, y2))
plt.legend(["prio 1", "prio 2", "gradual"])

plt.subplot(2, 3, 5)
plt.title("progressive")
plt.plot(x, y1)
plt.plot(x, y2)
plt.plot(x, progressive(y1, y2))
plt.legend(["prio 1", "prio 2", "progressive"])

plt.subplot(2, 3, 6)
plt.title("predictive")
plt.plot(x, y1)
plt.plot(x, y2)
plt.plot(x, predictive(y1, y2, .95))
plt.legend(["prio 1", "prio 2", "predictive"])

plt.show()

