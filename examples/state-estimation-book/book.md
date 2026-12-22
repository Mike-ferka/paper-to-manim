---
title: Estimating a Hidden State
author: A. Sample
lang: en
---

# Preface {.unnumbered}

A short book about guessing well.

# Averages and Uncertainty

## What a measurement tells you

A sensor never reports the truth. It reports the truth plus noise. If the true value is $x$, one reading is

$$z = x + v$$

where $v$ is random noise with mean zero. We describe the size of the noise by its variance

$$\sigma^2 = \mathbb{E}\left[(z - x)^2\right]$$

A wide bell curve means a vague sensor, and a narrow one means a sharp sensor.

## Averaging helps

If we average $n$ independent readings, the variance falls:

$$\operatorname{Var}(\bar{z}) = \frac{\sigma^2}{n}$$

Four readings halve the standard deviation. This is the first hint that combining information always helps.

# Combining Two Guesses

## Weighted averages

Suppose two sensors report $z_1$ and $z_2$ with variances $\sigma_1^2$ and $\sigma_2^2$. A blend uses a weight $K$ between zero and one:

$$\hat{x} = z_1 + K (z_2 - z_1)$$

When $K$ is zero we ignore the second sensor. When $K$ is one we trust it completely.

## The best weight

The variance of the blend is a parabola in $K$:

$$P(K) = (1-K)^2 \sigma_1^2 + K^2 \sigma_2^2$$

Setting the derivative to zero gives

$$K = \frac{\sigma_1^2}{\sigma_1^2 + \sigma_2^2}$$

The result leans toward the sharper sensor. The fused variance is smaller than either one:

$$\frac{1}{P} = \frac{1}{\sigma_1^2} + \frac{1}{\sigma_2^2}$$

# When the State Moves

## Prediction spreads out

A moving object is described by $x_{k+1} = a x_k + w_k$. Prediction moves the bell curve and widens it:

$$P_{k+1} = a^2 P_k + q$$

# The Kalman Filter

## Predict, then correct

The filter repeats two steps. It predicts with the motion model of Chapter 3, then corrects using the best weight from Chapter 2:

$$K_k = \frac{P_k^-}{P_k^- + r}, \qquad \hat{x}_k = \hat{x}_k^- + K_k (z_k - \hat{x}_k^-)$$

The noise in $z_k$ is exactly the noise of Chapter 1.

## Settling down

The variance shrinks after each measurement, $P_k = (1 - K_k) P_k^-$, and grows after each prediction. The two effects balance, and $K_k$ settles to a constant.
