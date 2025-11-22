#!/bin/bash
# This will show you the exact line to fix
echo "Current Redis config (line 16):"
sed -n '16p' .env
echo ""
echo "It should look like this (without quotes):"
echo "REDIS_URL=rediss://default:YOUR_PASSWORD@skilled-giraffe-35084.upstash.io:6379"
echo ""
echo "Or with quotes (make sure to close them):"
echo 'REDIS_URL="rediss://default:YOUR_PASSWORD@skilled-giraffe-35084.upstash.io:6379"'
